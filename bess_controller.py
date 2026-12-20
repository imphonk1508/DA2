import numpy as np
from bess_model import OperatingLimits, SimulationConfig  # UPDATED: Import SimulationConfig


class BESSController:
    """
    Bộ điều khiển trung tâm EMS thực thi phối hợp PV - BESS - Grid, Peak Shaving,
    Volt-VAr Droop, Soft Derating, Hysteresis Interlock và Latching Trip.
    """
    def __init__(
        self,
        limits: OperatingLimits,
        peak_threshold_kw=SimulationConfig.PEAK_THRESHOLD_KW,
        enable_tou_charging: bool = False,
        tou_target_soc: float = 65.0,
        tou_charge_power_kw: float = 80.0,
    ):
        self.limits = limits
        self.mode = "AUTO"

        self.peak_threshold_kw = float(peak_threshold_kw)
        self.enable_tou_charging = bool(enable_tou_charging)
        self.tou_start_hour = 0.0
        self.tou_end_hour = 5.0
        self.tou_target_soc = float(tou_target_soc)
        self.tou_hysteresis_soc = 2.0  # Dải trễ (deviation/hysteresis) chống bật/tắt lặp khi sạc TOU
        self.tou_charge_power_kw = float(tou_charge_power_kw)
        self._tou_charging_active = False
        self.soc_hysteresis = 2.0
        self.soc_derate_band = 5.0
        self.v_deadband_pu = 0.01
        self.k_droop_kvar_per_pu = 1500.0
        self.safe_reset_temp_margin = 5.0
        self.voltage_holdoff_steps = 6  # Số chu kỳ giữ khóa tối thiểu (12 phút) khi sụt/quá áp DC chống chattering
        self.max_reclose_attempts = 3   # Số lần tự đóng lại tối đa trước khi khóa cứng Lockout
        self.reclaim_steps = 8          # Số chu kỳ vận hành ổn định liên tục (16 phút) để xóa bộ đếm đóng lại

        self.interlock_charge = False
        self.interlock_discharge = False
        self._v_dis_holdoff = 0
        self._v_chg_holdoff = 0
        self._uv_trip_count = 0
        self._ov_trip_count = 0
        self._uv_healthy_steps = 0
        self._ov_healthy_steps = 0
        self.dc_lockout = False
        self.dc_lockout_reason = ""
        self.ai_preventive_trip = False
        self.ai_trip_reason = ""
        self.ai_derate_factor = 1.0  # Hệ số giảm tải mềm phòng ngừa từ tầng AI (1.0 = không giảm)
        self.emergency_trip = False
        self.alarm_status = "NORMAL"
        self.alarm_code = 0  # 0: Normal, 1: Low SOC/UV, 2: High SOC/OV, 3: High Temp, 4: Trip/Lockout, 5: Overcurrent, 6: Low SOH

    def trigger_ai_preventive_shutdown(self, reason: str):
        """
        Kích hoạt Ngắt phòng ngừa sớm từ tầng AI (chỉ gọi khi đã có Xác nhận vật lý).
        Chuyển trạng thái sang Latched Trip yêu cầu Admin kiểm tra & Reset.
        """
        self.ai_preventive_trip = True
        self.ai_trip_reason = reason
        self.emergency_trip = True
        self.interlock_charge = True
        self.interlock_discharge = True
        self.alarm_code = 4
        self.alarm_status = f"AI NGẮT PHÒNG NGỪA (LATCHED): {reason} Yêu cầu Admin kiểm tra & Reset!"

    def reset_trip(self, current_temp: float) -> bool:
        """
        Đóng gói hàm giải trừ lỗi khẩn cấp / Lockout / AI Preventive Shutdown có kiểm tra an toàn nhiệt độ.
        """
        safe_temp = self.limits.temp_critical - self.safe_reset_temp_margin
        if current_temp < safe_temp:
            self.emergency_trip = False
            self.dc_lockout = False
            self.dc_lockout_reason = ""
            self.ai_preventive_trip = False
            self.ai_trip_reason = ""
            self.ai_derate_factor = 1.0
            self.interlock_charge = False
            self.interlock_discharge = False
            self._v_dis_holdoff = 0
            self._v_chg_holdoff = 0
            self._uv_trip_count = 0
            self._ov_trip_count = 0
            self._uv_healthy_steps = 0
            self._ov_healthy_steps = 0
            self.alarm_code = 0
            self.alarm_status = "NORMAL"
            return True
        return False

    def check_protection_and_alarms(self, soc: float, soh: float, temp: float, v_dc: float, i_dc: float):
        """
        Kiểm tra các giới hạn an toàn, duy trì trạng thái Trip/Lockout Latching và khóa Interlock có Hysteresis + Hold-off.
        """
        if temp >= self.limits.temp_critical:
            self.emergency_trip = True

        if self.emergency_trip:
            self.interlock_charge = True
            self.interlock_discharge = True
            self.alarm_code = 4
            if self.ai_preventive_trip and temp < self.limits.temp_critical:
                self.alarm_status = (
                    f"AI NGẮT PHÒNG NGỪA (LATCHED): {self.ai_trip_reason} Yêu cầu Admin kiểm tra & Reset!"
                )
            elif self.dc_lockout and temp < self.limits.temp_critical:
                self.alarm_status = (
                    f"LOCKOUT KHẨN CẤP (LATCHED): {self.dc_lockout_reason} "
                    f"(vượt {self.max_reclose_attempts} lần tự đóng lại). Yêu cầu kiểm tra & Reset!"
                )
            else:
                self.alarm_status = (
                    f"TRIP KHẨN CẤP (LATCHED): Nhiệt độ ({temp:.1f}°C). "
                    f"Yêu cầu làm mát dưới {self.limits.temp_critical - self.safe_reset_temp_margin:.0f}°C trước khi Reset!"
                )
            return self.emergency_trip, self.alarm_status, self.alarm_code

        alarms = []
        self.alarm_code = 0

        if temp >= self.limits.temp_max:
            self.alarm_code = 3
            alarms.append(f"CẢNH BÁO: Nhiệt độ cao ({temp:.1f}°C) - Đang giảm tải tuyến tính")

        # Khóa liên động XẢ có dải trễ Hysteresis + Bảo vệ Sụt áp DC (có Hold-off & Auto-reclosing Lockout)
        if soc <= self.limits.soc_min or v_dc <= self.limits.v_dc_min:
            self.interlock_discharge = True
            if v_dc <= self.limits.v_dc_min:
                self._uv_healthy_steps = 0
                if self._v_dis_holdoff == 0:
                    self._uv_trip_count += 1
                self._v_dis_holdoff = self.voltage_holdoff_steps
                if self._uv_trip_count >= self.max_reclose_attempts:
                    self.dc_lockout = True
                    self.dc_lockout_reason = f"Sụt áp DC liên tiếp ({v_dc:.1f}V)"
                    self.emergency_trip = True
                    self.interlock_charge = True
                    self.alarm_code = 4
                    self.alarm_status = (
                        f"LOCKOUT KHẨN CẤP (LATCHED): {self.dc_lockout_reason} "
                        f"(vượt {self.max_reclose_attempts} lần tự đóng lại). Yêu cầu kiểm tra & Reset!"
                    )
                    return self.emergency_trip, self.alarm_status, self.alarm_code
        elif self.interlock_discharge:
            if self._v_dis_holdoff > 0:
                self._v_dis_holdoff -= 1
            if (
                self._v_dis_holdoff == 0
                and soc >= (self.limits.soc_min + self.soc_hysteresis)
                and v_dc > (self.limits.v_dc_min + 10.0)
            ):
                self.interlock_discharge = False
        elif self._uv_trip_count > 0 and v_dc > (self.limits.v_dc_min + 20.0):
            # Thời gian hồi phục (Reclaim Time): ổn định đủ reclaim_steps chu kỳ mới xóa bộ đếm đóng lại
            self._uv_healthy_steps += 1
            if self._uv_healthy_steps >= self.reclaim_steps:
                self._uv_trip_count = 0
                self._uv_healthy_steps = 0

        if self.interlock_discharge:
            if self.alarm_code == 0:
                self.alarm_code = 1
            reason = f"SOC chạm đáy ({soc:.1f}%)" if soc < (self.limits.soc_min + self.soc_hysteresis) else f"Sụt áp DC ({v_dc:.1f}V)"
            alarms.append(f"INTERLOCK XẢ (Mở lại tại {self.limits.soc_min + self.soc_hysteresis:.0f}%): {reason}")

        # Khóa liên động SẠC có dải trễ Hysteresis + Bảo vệ Quá áp DC (có Hold-off & Auto-reclosing Lockout)
        if soc >= self.limits.soc_max or v_dc >= self.limits.v_dc_max:
            self.interlock_charge = True
            if v_dc >= self.limits.v_dc_max:
                self._ov_healthy_steps = 0
                if self._v_chg_holdoff == 0:
                    self._ov_trip_count += 1
                self._v_chg_holdoff = self.voltage_holdoff_steps
                if self._ov_trip_count >= self.max_reclose_attempts:
                    self.dc_lockout = True
                    self.dc_lockout_reason = f"Quá áp DC liên tiếp ({v_dc:.1f}V)"
                    self.emergency_trip = True
                    self.interlock_discharge = True
                    self.alarm_code = 4
                    self.alarm_status = (
                        f"LOCKOUT KHẨN CẤP (LATCHED): {self.dc_lockout_reason} "
                        f"(vượt {self.max_reclose_attempts} lần tự đóng lại). Yêu cầu kiểm tra & Reset!"
                    )
                    return self.emergency_trip, self.alarm_status, self.alarm_code
        elif self.interlock_charge:
            if self._v_chg_holdoff > 0:
                self._v_chg_holdoff -= 1
            if (
                self._v_chg_holdoff == 0
                and soc <= (self.limits.soc_max - self.soc_hysteresis)
                and v_dc < (self.limits.v_dc_max - 10.0)
            ):
                self.interlock_charge = False
        elif self._ov_trip_count > 0 and v_dc < (self.limits.v_dc_max - 20.0):
            # Thời gian hồi phục (Reclaim Time): ổn định đủ reclaim_steps chu kỳ mới xóa bộ đếm đóng lại
            self._ov_healthy_steps += 1
            if self._ov_healthy_steps >= self.reclaim_steps:
                self._ov_trip_count = 0
                self._ov_healthy_steps = 0

        if self.interlock_charge:
            if self.alarm_code == 0:
                self.alarm_code = 2
            reason = f"SOC đầy ({soc:.1f}%)" if soc > (self.limits.soc_max - self.soc_hysteresis) else f"Quá áp DC ({v_dc:.1f}V)"
            alarms.append(f"INTERLOCK SẠC (Mở lại tại {self.limits.soc_max - self.soc_hysteresis:.0f}%): {reason}")

        if abs(i_dc) > self.limits.i_dc_max:
            if self.alarm_code == 0:
                self.alarm_code = 5
            alarms.append(f"CẢNH BÁO: Quá dòng DC ({abs(i_dc):.1f}A > {self.limits.i_dc_max:.0f}A)")
        if soh <= self.limits.soh_min:
            if self.alarm_code == 0:
                self.alarm_code = 6
            alarms.append(f"BẢO TRÌ: SOH suy giảm dưới ngưỡng ({soh:.2f}%)")

        self.alarm_status = " | ".join(alarms) if alarms else "NORMAL"
        return self.emergency_trip, self.alarm_status, self.alarm_code

    def compute_pq_commands(self, soc: float, temp: float, p_load_kw: float, p_pv_kw: float,
                            grid_v_pu: float, p_set_manual: float = 0.0, q_set_manual: float = 0.0,
                            sim_hour: float = None):
        """
        Tính toán lệnh điều khiển P/Q với khả năng tự nhận thức giới hạn công suất biểu kiến S_max tại EMS.
        Hỗ trợ thêm sạc lưới giờ thấp điểm (TOU Off-Peak Charging: 00:00 - 05:00) khi enable_tou_charging=True.
        """
        if self.emergency_trip:
            return 0.0, 0.0

        # --- BƯỚC 1: TÍNH TOÁN LỆNH P/Q MỤC TIÊU THEO CHẾ ĐỘ ---
        if self.mode == "AUTO":
            net_demand_kw = p_load_kw - p_pv_kw

            if (
                self.enable_tou_charging
                and sim_hour is not None
                and self.tou_start_hour <= sim_hour < self.tou_end_hour
            ):
                # Khung giờ thấp điểm (00:00 - 05:00): Chỉ sạc TOU (có deviation/hysteresis) hoặc STANDBY, không xả cắt đỉnh
                if soc <= (self.tou_target_soc - self.tou_hysteresis_soc):
                    self._tou_charging_active = True
                elif soc >= self.tou_target_soc:
                    self._tou_charging_active = False
                p_cmd = -self.tou_charge_power_kw if self._tou_charging_active else 0.0
            else:
                self._tou_charging_active = False
                if net_demand_kw < 0.0:
                    p_cmd = net_demand_kw
                elif net_demand_kw > self.peak_threshold_kw:
                    p_cmd = net_demand_kw - self.peak_threshold_kw
                else:
                    p_cmd = 0.0

            # Điều khiển Volt-VAr Droop liên tục
            delta_v_pu = 1.0 - grid_v_pu
            if abs(delta_v_pu) > self.v_deadband_pu:
                q_cmd = np.sign(delta_v_pu) * (abs(delta_v_pu) - self.v_deadband_pu) * self.k_droop_kvar_per_pu
            else:
                q_cmd = 0.0
        else:
            p_cmd = float(p_set_manual)
            q_cmd = float(q_set_manual)

        # --- BƯỚC 2: KHÓA LIÊN ĐỘNG (INTERLOCK) VÀ GIẢM TẢI MỀM THEO SOC ---
        soc_low_start = self.limits.soc_min + self.soc_derate_band
        soc_high_start = self.limits.soc_max - self.soc_derate_band

        if p_cmd > 0.0:
            if self.interlock_discharge:
                p_cmd = 0.0
            elif soc < soc_low_start:
                soc_factor = np.clip((soc - self.limits.soc_min) / self.soc_derate_band, 0.0, 1.0)
                p_cmd *= soc_factor

        elif p_cmd < 0.0:
            if self.interlock_charge:
                p_cmd = 0.0
            elif soc > soc_high_start:
                soc_factor = np.clip((self.limits.soc_max - soc) / self.soc_derate_band, 0.0, 1.0)
                p_cmd *= soc_factor

        # --- BƯỚC 3: GIẢM TẢI NHIỆT ĐỘ TUYẾN TÍNH (LINEAR THERMAL DERATING) ---
        if temp >= self.limits.temp_max:
            temp_span = self.limits.temp_critical - self.limits.temp_max
            thermal_factor = np.clip((self.limits.temp_critical - temp) / temp_span, 0.0, 1.0)
            p_cmd *= thermal_factor
            q_cmd *= thermal_factor

        # --- BƯỚC 3B: GIẢM TẢI MỀM PHÒNG NGỪA TỪ TẦNG AI (PREDICTIVE PRE-DERATING) ---
        if 0.0 <= self.ai_derate_factor < 1.0:
            p_cmd *= self.ai_derate_factor
            q_cmd *= self.ai_derate_factor

        # --- BƯỚC 4: EMS CHỦ ĐỘNG KẸP BIÊN P_CMD VÀ Q_CMD THEO S_MAX_KVA (P-PRIORITY) ---
        # FIXME / UPDATED: EMS tự nhận thức giới hạn công suất biểu kiến S_max để kẹp lệnh Q_cmd (Volt-VAr)
        # trước khi gửi xuống PCS, ngăn chặn việc yêu cầu công suất phản kháng vượt định mức khi sụt áp sâu.
        p_cmd = float(np.clip(p_cmd, -self.limits.p_max_kw, self.limits.p_max_kw))
        q_avail_kvar = np.sqrt(max(0.0, (self.limits.s_max_kva ** 2) - (p_cmd ** 2)))
        q_limit_kvar = min(self.limits.q_max_kvar, q_avail_kvar)
        q_cmd = float(np.clip(q_cmd, -q_limit_kvar, q_limit_kvar))

        return p_cmd, q_cmd