import numpy as np


class SimulationConfig:
    """
    Cấu hình trung tâm cho toàn bộ hệ thống mô phỏng BESS, OPC UA và SCADA.
    """
    CSV_FILENAME = "bess_scada_history.csv"
    OPCUA_ENDPOINT = "opc.tcp://127.0.0.1:4840/freeopcua/server/"
    OPCUA_NAMESPACE = "http://bess.simulation.vn"

    SIM_DT_SEC = 120.0                # Chu kỳ mô phỏng vật lý = 120 giây (2 phút)
    SERVER_SLEEP_SEC = 1.0            # Chu kỳ quét thực tế của OPC UA Server [giây]
    SCADA_REFRESH_SEC = 1.0           # Chu kỳ làm mới giao diện SCADA HMI [giây]
    REALTIME_SLEEP_SEC = SERVER_SLEEP_SEC  # Giữ tương thích ngược
    LOG_BUFFER_SIZE = 5               # Số bản ghi gom vào RAM trước khi flush xuống ổ cứng
    SCADA_TAIL_ROWS = 120            # Số dòng cuối tối đa đọc lên đồ thị SCADA

    C_NOMINAL_AH = 700.0             # Dung lượng định mức tổ hợp pin [Ah]
    V_NOMINAL_V = 720.0              # Điện áp định mức tổ hợp pin [V]
    INITIAL_SOC = 50.0               # Trạng thái sạc ban đầu [%]
    INITIAL_SOH = 100.0              # Trạng thái sức khỏe ban đầu [%]
    PEAK_THRESHOLD_KW = 120.0        # Ngưỡng công suất cắt đỉnh tại PCC [kW]
    LOAD_TAN_PHI = 0.3287            # Tỷ số Q_load / P_load ứng với cos(phi) = 0.95
    INTERLOCK_RAMP_MULTIPLIER = 5.0  # Hệ số tăng tốc Fast Ramp-Down khi chạm Interlock


class OperatingLimits:
    """
    Bảng thông số giới hạn vận hành và định mức hệ thống BESS.
    """
    def __init__(self):
        self.soc_min = 10.0          # Ngưỡng SOC tối thiểu cho phép xả [%]
        self.soc_max = 90.0          # Ngưỡng SOC tối đa cho phép sạc [%]
        self.soh_min = 70.0          # Ngưỡng SOH cảnh báo thay thế pin [%]
        self.temp_max = 45.0         # Nhiệt độ bắt đầu giảm tải (Thermal Derating) [°C]
        self.temp_critical = 55.0    # Nhiệt độ ngắt bảo vệ khẩn cấp (Trip) [°C]
        self.v_dc_min = 600.0        # Điện áp DC tối thiểu cho phép [V]
        self.v_dc_max = 850.0        # Điện áp DC tối đa cho phép [V]
        self.i_dc_max = 350.0        # Dòng điện DC định mức tối đa [A]
        self.s_max_kva = 250.0       # Công suất biểu kiến định mức của PCS [kVA]
        self.p_max_kw = 200.0        # Công suất tác dụng định mức tối đa của PCS [kW]
        self.q_max_kvar = 150.0      # Công suất phản kháng định mức tối đa của PCS [kVAr]


class BatteryPack:
    """
    Mô hình toán học Tổ hợp Pin Lithium-ion (LFP) quy mô 504 kWh (700 Ah, 720 V).
    """
    def __init__(
        self,
        c_nominal_ah=SimulationConfig.C_NOMINAL_AH,
        v_nominal=SimulationConfig.V_NOMINAL_V,
        initial_soc=SimulationConfig.INITIAL_SOC,
        initial_soh=SimulationConfig.INITIAL_SOH
    ):
        self.c_nominal_ah = float(c_nominal_ah)
        self.v_nominal = float(v_nominal)
        self.e_nominal_kwh = (self.c_nominal_ah * self.v_nominal) / 1000.0

        self.initial_soc = float(initial_soc)
        self.soc = float(initial_soc)
        self.soh = float(initial_soh)
        self.temp = 28.0

        # Thông số vật lý điện - nhiệt
        self.r_base_ohm = 0.04                # Nội trở thuần ở vùng SOC trung tâm [Ohm]
        self.r_fault_adder_ohm = 0.0          # Nội trở tăng thêm khi mô phỏng sự cố tiếp xúc/lão hóa [Ohm]
        self.r_internal = 0.04                # Nội trở tổng thực tế (bao gồm phân cực) [Ohm]
        self.c_thermal_j_per_c = 1.8e5        # Nhiệt dung hiệu dụng của khối pin [J/°C]
        self.h_cooling_nominal = 180.0        # Hệ số làm mát HVAC định mức [W/°C]
        self.h_cooling_w_per_c = 180.0        # Hệ số làm mát HVAC hiện hành (giảm khi hỏng quạt) [W/°C]
        self.q_fault_heat_w = 0.0             # Nhiệt lượng tỏa bất thường nội bộ khi sự cố Thermal Runaway [W]

        self.v_dc = self._calculate_ocv(self.soc)
        self.i_dc = 0.0
        self.p_dc_kw = 0.0
        self.c_rate = 0.0
        self.ah_throughput = 0.0

    def _calculate_ocv(self, soc):
        """
        UPDATED: Phương trình đường cong OCV(SOC) của pin LFP có độ dốc biên thực tế
        ở vùng < 18% và > 85% để phản ánh chính xác sụt áp/quá áp cực đoan.
        """
        s = np.clip(soc / 100.0, 0.005, 0.995)
        ocv = (
            self.v_nominal
            + 40.0 * (s - 0.5)
            - 75.0 * np.exp(-14.0 * s)
            + 75.0 * np.exp(-14.0 * (1.0 - s))
        )
        return float(ocv)

    def _calculate_dynamic_resistance(self, soc):
        """
        UPDATED: Nội trở phân cực tăng phi tuyến khi SOC rơi vào vùng biên (< 18% hoặc > 85%).
        Giúp tái hiện chuẩn xác hiện tượng Voltage Sag (V_DC < 600V) khi xả dòng ~300A tại SOC = 15%.
        """
        s = np.clip(soc / 100.0, 0.01, 0.99)
        low_soc_polarization = 0.42 * np.exp(-16.0 * (s - 0.05))
        high_soc_polarization = 0.38 * np.exp(-16.0 * (0.95 - s))
        return float(self.r_base_ohm + self.r_fault_adder_ohm + low_soc_polarization + high_soc_polarization)

    def step(self, p_dc_req_kw, ambient_temp, dt_sec):
        """
        Cập nhật trạng thái vật lý của Pin qua bước thời gian dt_sec [giây].
        """
        ocv = self._calculate_ocv(self.soc)
        self.r_internal = self._calculate_dynamic_resistance(self.soc)

        # 1. Giải phương trình bậc 2 cân bằng công suất cực DC: R_int * I^2 - OCV * I + P_dc = 0
        # Đảm bảo V_DC * I_DC = P_DC chính xác kể cả khi nội trở phân cực tăng cao ở vùng biên SOC
        p_dc_w = float(p_dc_req_kw) * 1000.0
        if ocv > 0.0 and self.r_internal > 0.0:
            discriminant = (ocv ** 2) - 4.0 * self.r_internal * p_dc_w
            if discriminant >= 0.0:
                self.i_dc = float((ocv - np.sqrt(discriminant)) / (2.0 * self.r_internal))
                self.p_dc_kw = float(p_dc_req_kw)
            else:
                # Giới hạn truyền tải công suất cực đại vật lý P_max = OCV^2 / (4 * R_int)
                self.i_dc = float(ocv / (2.0 * self.r_internal))
                self.p_dc_kw = float((ocv * self.i_dc - self.r_internal * (self.i_dc ** 2)) / 1000.0)
        else:
            self.i_dc = 0.0
            self.p_dc_kw = 0.0

        self.c_rate = abs(self.i_dc) / self.c_nominal_ah

        # 2. Điện áp cực DC: V_DC = OCV - I_DC * R_int
        self.v_dc = float(ocv - self.i_dc * self.r_internal)

        # 3. Cập nhật SOC bằng Đếm Coulomb
        c_actual_ah = self.c_nominal_ah * (self.soh / 100.0)
        delta_ah = self.i_dc * (dt_sec / 3600.0)
        delta_soc = (delta_ah / c_actual_ah) * 100.0

        self.soc = float(np.clip(self.soc - delta_soc, 0.0, 100.0))
        self.ah_throughput += abs(delta_ah)

        # 4. Phương trình cân bằng nhiệt động học [°C]
        # Phần nội trở sự cố (r_fault_adder_ohm) đại diện sụt áp quá độ/tiếp xúc tức thời, không làm sốc nhiệt lõi cell trong 1 bước 2 phút
        r_cell_thermal = max(self.r_base_ohm, self.r_internal - self.r_fault_adder_ohm)
        q_joule_w = (self.i_dc ** 2) * r_cell_thermal + self.q_fault_heat_w
        q_cooling_w = self.h_cooling_w_per_c * (self.temp - ambient_temp)
        d_temp = ((q_joule_w - q_cooling_w) * dt_sec) / self.c_thermal_j_per_c
        self.temp = float(self.temp + d_temp)

        # 5. Phương trình suy giảm SOH thực nghiệm
        temp_stress = np.exp(0.035 * max(0.0, self.temp - 25.0))
        crate_stress = 1.0 + 0.5 * (self.c_rate ** 2)
        degradation = abs(delta_soc) * 0.00003 * temp_stress * crate_stress
        self.soh = float(max(0.0, self.soh - degradation))

        return self.soc, self.soh, self.v_dc, self.i_dc, self.temp, self.c_rate


class PCSInverter:
    """
    Mô hình Bộ biến tần chuyển đổi công suất hai chiều (PCS / Inverter).
    """
    def __init__(self, limits: OperatingLimits):
        self.limits = limits
        self.eta_chg = 0.96
        self.eta_dis = 0.96
        self.p_ac_kw = 0.0
        self.q_ac_kvar = 0.0
        self.s_kva = 0.0
        self.status = "STANDBY"
        self.max_ramp_kw_per_min = 60.0
        self.interlock_ramp_multiplier = SimulationConfig.INTERLOCK_RAMP_MULTIPLIER

    def execute_pq(self, p_cmd_kw, q_cmd_kvar, dt_sec=SimulationConfig.SIM_DT_SEC, is_tripped=False, is_interlocked=False):
        """
        Thực thi lệnh công suất P/Q có xét giới hạn định mức S_max, Ramp-rate và hiệu suất chuyển đổi.
        """
        if is_tripped:
            # Khi bị Trip khẩn cấp (Kịch bản 3), cắt máy cắt tức thời về 0 kW để bảo vệ cháy nổ
            self.p_ac_kw = 0.0
            self.q_ac_kvar = 0.0
            self.s_kva = 0.0
            self.status = "FAULT"
            return 0.0

        p_target = float(np.clip(p_cmd_kw, -self.limits.p_max_kw, self.limits.p_max_kw))
        q_target = float(np.clip(q_cmd_kvar, -self.limits.q_max_kvar, self.limits.q_max_kvar))

        base_step_kw = self.max_ramp_kw_per_min * (dt_sec / 60.0)
        delta_p = p_target - self.p_ac_kw

        # Khi chạm Interlock (Kịch bản 1, 2, 5): Giảm tải nhanh x5 lần (Fast Ramp-Down) nhưng không cắt đột ngột
        if is_interlocked and p_target == 0.0:
            fast_step_kw = base_step_kw * self.interlock_ramp_multiplier
            if abs(delta_p) > fast_step_kw:
                p_ac = self.p_ac_kw + np.sign(delta_p) * fast_step_kw
            else:
                p_ac = 0.0
        else:
            if abs(delta_p) > base_step_kw:
                p_ac = self.p_ac_kw + np.sign(delta_p) * base_step_kw
            else:
                p_ac = p_target

        q_max_dyn = np.sqrt(max(0.0, (self.limits.s_max_kva ** 2) - (p_ac ** 2)))
        q_ac = float(np.sign(q_target) * min(abs(q_target), q_max_dyn))

        self.p_ac_kw = float(p_ac)
        self.q_ac_kvar = float(q_ac)
        self.s_kva = float(np.sqrt(self.p_ac_kw ** 2 + self.q_ac_kvar ** 2))

        if self.p_ac_kw > 0.05:
            self.status = "DISCHARGING"
            p_dc_kw = self.p_ac_kw / self.eta_dis
        elif self.p_ac_kw < -0.05:
            self.status = "CHARGING"
            p_dc_kw = self.p_ac_kw * self.eta_chg
        else:
            self.status = "STANDBY"
            self.p_ac_kw = 0.0
            p_dc_kw = 0.0

        return float(p_dc_kw)


class PowerMeterAndEnvironment:
    """
    Mô hình Nguồn phát Điện mặt trời (Solar PV), Phụ tải (Load) và Đồng hồ đo điểm đấu nối chung (PCC).
    """
    def __init__(self, load_tan_phi=SimulationConfig.LOAD_TAN_PHI):
        self.p_pv_kw = 0.0
        self.p_load_kw = 0.0
        self.q_load_kvar = 0.0
        self.load_tan_phi = float(load_tan_phi)
        self.p_grid_kw = 0.0
        self.q_grid_kvar = 0.0
        self.grid_v_pu = 1.0
        self.ambient_temp = 28.0
        self.power_balance_error_kw = 0.0

        # Trạng thái ngẫu nhiên có tương quan thời gian (AR(1) + sự kiện thực tế cho dữ liệu AI)
        self._last_sim_hour = -1.0
        self._daily_cloud_base = 0.90
        self._daily_temp_offset = 0.0
        self._daily_load_scale = 1.0
        self._cloud_state = 0.92
        self._cloud_dip_steps = 0
        self._cloud_dip_depth = 1.0
        self._cloud_dip_smooth = 1.0
        self._load_ar_noise = 0.0
        self._load_step_kw = 0.0
        self._load_step_steps = 0
        self._grid_v_ar = 0.0

    def _update_daily_regime(self):
        """
        Cập nhật đặc trưng thời tiết & loại ngày mới (4 chế độ thực tế):
        - 45% Nắng đẹp (88–100% bức xạ)
        - 28% Mây rải rác (60–85% bức xạ)
        - 15% U ám nhiều mây (30–55% bức xạ)
        - 12% Mưa dầm / âm u dày đặc không nắng (6–18% bức xạ khuếch tán, trời mát)
        """
        weather_roll = np.random.random()
        if weather_roll < 0.45:
            self._daily_cloud_base = float(np.random.uniform(0.88, 1.00))  # Ngày nắng đẹp
            self._daily_temp_offset = float(np.random.uniform(0.5, 4.0))
        elif weather_roll < 0.73:
            self._daily_cloud_base = float(np.random.uniform(0.60, 0.85))  # Ngày mây rải rác
            self._daily_temp_offset = float(np.random.uniform(-1.5, 2.0))
        elif weather_roll < 0.88:
            self._daily_cloud_base = float(np.random.uniform(0.30, 0.55))  # Ngày u ám nhiều mây
            self._daily_temp_offset = float(np.random.uniform(-3.0, 0.5))
        else:
            self._daily_cloud_base = float(np.random.uniform(0.06, 0.18))  # Ngày mưa dầm / không nắng
            self._daily_temp_offset = float(np.random.uniform(-5.5, -2.5))
        self._cloud_state = self._daily_cloud_base
        self._daily_load_scale = float(np.random.uniform(0.85, 1.15))

    def update_environment(self, sim_hour, scenario="NORMAL", deterministic=False):
        """
        Cập nhật điều kiện biên môi trường, phụ tải và lưới điện.
        - deterministic=True: Trơn, lặp lại được 100% cho kiểm chứng toán học V&V.
        - deterministic=False: Có mây trôi AR(1), đóng/cắt phụ tải đột biến, biến thiên ngày-đêm thực tế cho huấn luyện AI.
        """
        if not deterministic:
            if self._last_sim_hour < 0.0 or sim_hour < self._last_sim_hour:
                self._update_daily_regime()
            self._last_sim_hour = sim_hour

        # 1. Nhiệt độ môi trường
        base_temp = 26.0 + 6.0 * np.sin(np.pi * (sim_hour - 6.0) / 12.0)
        if deterministic:
            self.ambient_temp = float(base_temp)
        else:
            self.ambient_temp = float(base_temp + self._daily_temp_offset + np.random.normal(0.0, 0.25))

        # 2. Công suất phát Solar PV
        if 6.0 <= sim_hour <= 18.0:
            clear_sky_pv = 210.0 * np.sin(np.pi * (sim_hour - 6.0) / 12.0)
            if deterministic:
                cloud_factor = 0.95
            else:
                # Quá trình AR(1) mượt mô phỏng độ che phủ mây liên tục theo chu kỳ 2 phút
                self._cloud_state = float(
                    np.clip(
                        0.90 * self._cloud_state + 0.10 * self._daily_cloud_base + np.random.normal(0.0, 0.015),
                        0.04, 1.02
                    )
                )
                # Xác suất thấp gặp đám mây đi qua kéo dài 5 - 12 bước (10 - 24 phút), làm mượt bằng bộ lọc bậc 1
                if self._cloud_dip_steps <= 0 and np.random.random() < 0.015:
                    self._cloud_dip_steps = int(np.random.randint(5, 13))
                    self._cloud_dip_depth = float(np.random.uniform(0.55, 0.82))
                if self._cloud_dip_steps > 0:
                    self._cloud_dip_steps -= 1
                    target_dip = self._cloud_dip_depth
                else:
                    target_dip = 1.0
                self._cloud_dip_smooth = float(0.68 * self._cloud_dip_smooth + 0.32 * target_dip)
                cloud_factor = float(np.clip(self._cloud_state * self._cloud_dip_smooth, 0.04, 1.02))
            self.p_pv_kw = float(max(0.0, clear_sky_pv * cloud_factor))
        else:
            self._cloud_dip_steps = 0
            self._cloud_dip_smooth = 1.0
            self.p_pv_kw = 0.0

        # 3. Nhu cầu phụ tải (Load) với biến thiên nền + đóng cắt tải công nghiệp đột biến
        base_load = 110.0 + 45.0 * (np.sin(np.pi * (sim_hour - 7.0) / 12.0) ** 2)
        evening_peak = 85.0 * np.exp(-0.5 * (((sim_hour - 19.5) / 2.0) ** 2))
        if deterministic:
            self.p_load_kw = float(base_load + evening_peak)
            self.grid_v_pu = float(1.0 - 0.025 * (self.p_load_kw - self.p_pv_kw) / 200.0)
        else:
            self._load_ar_noise = float(0.78 * self._load_ar_noise + np.random.normal(0.0, 4.5))
            # Mô phỏng đóng/cắt máy móc/chiller công suất 10-35 kW kéo dài 2-12 bước (4-24 phút)
            if self._load_step_steps <= 0 and np.random.random() < 0.05:
                self._load_step_steps = int(np.random.randint(2, 13))
                self._load_step_kw = float(np.random.choice([-1.0, 1.0]) * np.random.uniform(10.0, 35.0))
            elif self._load_step_steps > 0:
                self._load_step_steps -= 1
                if self._load_step_steps == 0:
                    self._load_step_kw = 0.0

            raw_load = (base_load + evening_peak) * self._daily_load_scale + self._load_ar_noise + self._load_step_kw
            self.p_load_kw = float(max(30.0, raw_load + np.random.normal(0.0, 2.0)))

            # Điện áp lưới có dao động AR(1) thực tế
            self._grid_v_ar = float(np.clip(0.80 * self._grid_v_ar + np.random.normal(0.0, 0.004), -0.04, 0.04))
            self.grid_v_pu = float(
                np.clip(1.0 - 0.025 * (self.p_load_kw - self.p_pv_kw) / 200.0 + self._grid_v_ar, 0.85, 1.10)
            )

        # --- GHI ĐÈ ĐIỀU KIỆN BIÊN VẬT LÝ THEO TỪNG KỊCH BẢN (SCENARIO OVERRIDES) ---
        if scenario == "SCENARIO_1_DEEP_DISCHARGE":
            # Kịch bản 1: Trời tối (P_PV = 0) hoặc mới hửng nắng nhẹ, phụ tải cao 230 kW
            self.p_pv_kw = 0.0
            self.p_load_kw = 230.0
            self.grid_v_pu = 0.98

        elif scenario == "SCENARIO_2_DC_UNDERVOLTAGE":
            # Kịch bản 2: Phụ tải đột ngột yêu cầu công suất xả cực đại (~320 kW -> BESS xả 200 kW ~ 300A DC)
            self.p_pv_kw = 0.0
            self.p_load_kw = 320.0
            self.grid_v_pu = 0.96

        elif scenario == "SCENARIO_3_THERMAL_RUNAWAY":
            # Kịch bản 3: Nhiệt độ môi trường nóng 40°C, hệ thống xả cao liên tục
            self.ambient_temp = 40.0
            self.p_pv_kw = 0.0
            self.p_load_kw = 310.0
            self.grid_v_pu = 0.97

        elif scenario == "SCENARIO_4_OVERLOAD_GRID_SAG":
            # Kịch bản 4: Phụ tải nhảy vọt lên 500 kW, điện áp lưới sụt sâu xuống 0.85 p.u (sụt 15%)
            self.p_pv_kw = 0.0
            self.p_load_kw = 500.0
            self.grid_v_pu = 0.85

        elif scenario == "SCENARIO_5_DC_OVERVOLTAGE":
            # Kịch bản 5: Giữa trưa bức xạ cực đại (P_PV = 260 kW), phụ tải thấp (60 kW) -> Dòng sạc cực lớn
            self.p_pv_kw = 260.0
            self.p_load_kw = 60.0
            self.grid_v_pu = 1.03

        elif scenario == "SCENARIO_6_CLOUD_TRANSIENT":
            # Kịch bản 6: Mây đen che đột ngột làm P_PV tụt xuống 15 kW ngay giữa trưa, phụ tải cao 300 kW
            # Yêu cầu đảo chiều từ sạc (-150 kW) sang xả (+165 kW) để kiểm chứng rõ Ramp-rate 60 kW/phút qua nhiều bước
            self.p_pv_kw = 15.0
            self.p_load_kw = 300.0
            self.grid_v_pu = 0.97

        self.q_load_kvar = float(self.p_load_kw * self.load_tan_phi)

    def measure_pcc(self, p_bess_ac_kw, q_bess_ac_kvar):
        """
        Phương trình cân bằng công suất tác dụng và phản kháng tại nút PCC.
        """
        self.p_grid_kw = float(self.p_load_kw - self.p_pv_kw - p_bess_ac_kw)
        self.q_grid_kvar = float(self.q_load_kvar - q_bess_ac_kvar)

        self.power_balance_error_kw = float(
            (self.p_grid_kw + self.p_pv_kw + p_bess_ac_kw) - self.p_load_kw
        )
        return self.p_grid_kw, self.q_grid_kvar