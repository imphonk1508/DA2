"""
Lõi mô phỏng thống nhất (Unified Simulation Engine) cho toàn bộ hệ thống BESS Digital Twin.
Dùng chung cho OPC UA Server, Bộ sinh dữ liệu AI, Kiểm chứng V&V và Bộ kiểm thử tự động (QA Tests)
để đảm bảo 100% nhất quán về thứ tự vòng lặp vật lý - điều khiển - bảo vệ.
"""

from bess_model import (
    SimulationConfig,
    OperatingLimits,
    BatteryPack,
    PCSInverter,
    PowerMeterAndEnvironment,
)
from bess_controller import BESSController


def apply_scenario_initial_conditions(
    scenario_code: str,
    battery: BatteryPack,
    pcs: PCSInverter,
    controller: BESSController,
):
    """
    Nạp trạng thái vật lý khởi đầu (Initial State Injection) cho từng kịch bản kiểm thử QA.
    """
    battery.h_cooling_w_per_c = battery.h_cooling_nominal
    battery.r_fault_adder_ohm = 0.0
    battery.q_fault_heat_w = 0.0

    controller.emergency_trip = False
    controller.dc_lockout = False
    controller.dc_lockout_reason = ""
    controller.ai_preventive_trip = False
    controller.ai_trip_reason = ""
    controller.ai_derate_factor = 1.0
    controller.interlock_charge = False
    controller.interlock_discharge = False
    controller._v_dis_holdoff = 0
    controller._v_chg_holdoff = 0
    controller._uv_trip_count = 0
    controller._ov_trip_count = 0
    controller._uv_healthy_steps = 0
    controller._ov_healthy_steps = 0
    controller._tou_charging_active = False
    controller.alarm_code = 0
    controller.alarm_status = "NORMAL"
    controller.mode = "AUTO"

    if scenario_code == "SCENARIO_1_DEEP_DISCHARGE":
        # Kịch bản 1: SOC = 5.0% (< 10%), trời tối, phụ tải cao
        battery.soc = 5.0
        battery.temp = 29.0
        pcs.p_ac_kw = 0.0

    elif scenario_code == "SCENARIO_2_DC_UNDERVOLTAGE":
        # Kịch bản 2: SOC = 15.0% (> 10%), nội trở tăng cao, xả 200 kW kéo V_DC < 600V
        battery.soc = 15.0
        battery.temp = 32.0
        battery.r_fault_adder_ohm = 0.22
        pcs.p_ac_kw = 200.0

    elif scenario_code == "SCENARIO_3_THERMAL_RUNAWAY":
        # Kịch bản 3: Hỏng HVAC (5 W/°C) + phát nhiệt nội bộ (2.2 kW), từ 52.5°C vượt 55°C -> Latched Trip
        battery.soc = 65.0
        battery.temp = 52.5
        battery.h_cooling_w_per_c = 5.0
        battery.q_fault_heat_w = 2200.0
        pcs.p_ac_kw = 180.0

    elif scenario_code == "SCENARIO_4_OVERLOAD_GRID_SAG":
        # Kịch bản 4: Quá tải 500 kW + Sụt áp lưới 0.85 p.u -> kẹp P = 200 kW, Q = 150 kVAr (S = 250 kVA)
        battery.soc = 70.0
        battery.temp = 31.0
        pcs.p_ac_kw = 180.0

    elif scenario_code == "SCENARIO_5_DC_OVERVOLTAGE":
        # Kịch bản 5: SOC = 84.5% (< 90%), nội trở cao khi sạc -200 kW đẩy V_DC > 850V trước khi chạm 90%
        battery.soc = 84.5
        battery.temp = 33.0
        battery.r_fault_adder_ohm = 0.40
        pcs.p_ac_kw = -190.0

    elif scenario_code == "SCENARIO_6_CLOUD_TRANSIENT":
        # Kịch bản 6: Đang sạc -150 kW thì mây đen che -> đảo chiều sang xả +165 kW qua 3 bước Ramp-rate
        battery.soc = 60.0
        battery.temp = 30.0
        pcs.p_ac_kw = -150.0

    else:  # "NORMAL"
        battery.soc = 50.0
        battery.temp = 28.0
        pcs.p_ac_kw = 0.0

    battery.initial_soc = battery.soc
    battery.v_dc = battery._calculate_ocv(battery.soc)
    battery.i_dc = 0.0
    pcs.q_ac_kvar = 0.0
    pcs.s_kva = abs(pcs.p_ac_kw)
    pcs.status = "STANDBY" if abs(pcs.p_ac_kw) <= 0.05 else ("DISCHARGING" if pcs.p_ac_kw > 0 else "CHARGING")


class BESSSimulator:
    """
    Đóng gói toàn bộ trạm BESS (BatteryPack + PCSInverter + PowerMeterAndEnvironment + BESSController)
    và thực thi 1 chu kỳ mô phỏng chuẩn hóa duy nhất.
    """
    def __init__(
        self,
        initial_soc: float = SimulationConfig.INITIAL_SOC,
        peak_threshold_kw: float = SimulationConfig.PEAK_THRESHOLD_KW,
        enable_tou_charging: bool = False,
        tou_target_soc: float = 65.0,
        tou_charge_power_kw: float = 80.0,
    ):
        self.limits = OperatingLimits()
        self.battery = BatteryPack(initial_soc=initial_soc)
        self.pcs = PCSInverter(self.limits)
        self.env = PowerMeterAndEnvironment()
        self.controller = BESSController(
            self.limits,
            peak_threshold_kw=peak_threshold_kw,
            enable_tou_charging=enable_tou_charging,
            tou_target_soc=tou_target_soc,
            tou_charge_power_kw=tou_charge_power_kw,
        )
        # Trạng thái máy cắt thiết bị (điều khiển từ tài khoản Admin trên SCADA)
        self.grid_breaker_closed = True       # True: Hòa lưới (Grid-Tied) | False: Cắt hòa lưới (Islanded)
        self.battery_breaker_closed = True    # True: Đóng Pin DC | False: Cắt cách ly tổ hợp Pin

    def apply_scenario(self, scenario_code: str):
        self.grid_breaker_closed = True
        self.battery_breaker_closed = True
        apply_scenario_initial_conditions(scenario_code, self.battery, self.pcs, self.controller)

    def repair_hvac(self, cooled_temp_c: float = 46.0):
        """Khôi phục hệ thống làm mát HVAC, dập nguồn nhiệt lỗi và hạ nhiệt độ dưới ngưỡng Reset (< 50°C)."""
        self.battery.h_cooling_w_per_c = self.battery.h_cooling_nominal
        self.battery.q_fault_heat_w = 0.0
        self.battery.temp = float(cooled_temp_c)

    def step(
        self,
        sim_hour: float,
        dt_sec: float = SimulationConfig.SIM_DT_SEC,
        scenario: str = "NORMAL",
        deterministic: bool = False,
        p_set_manual: float = 0.0,
        q_set_manual: float = 0.0,
        allow_tou_in_normal: bool = True,
    ) -> dict:
        """
        Thực thi 1 bước mô phỏng vật lý - điều khiển - bảo vệ thống nhất.
        """
        soc_prev = self.battery.soc

        # 1. Cập nhật điều kiện biên môi trường, PV, phụ tải, lưới
        self.env.update_environment(sim_hour, scenario=scenario, deterministic=deterministic)

        # 2. Tính lệnh P/Q tại EMS (chỉ cho phép sạc TOU khi đang hòa lưới & trạng thái NORMAL)
        orig_tou = self.controller.enable_tou_charging
        orig_peak = self.controller.peak_threshold_kw
        if not allow_tou_in_normal or scenario != "NORMAL" or not self.grid_breaker_closed:
            self.controller.enable_tou_charging = False
        if not self.grid_breaker_closed:
            # Chế độ độc lập (Cắt hòa lưới): BESS phải tự gánh toàn bộ chênh lệch P_Load - P_PV (ngưỡng lưới = 0 kW)
            self.controller.peak_threshold_kw = 0.0

        p_cmd, q_cmd = self.controller.compute_pq_commands(
            self.battery.soc,
            self.battery.temp,
            self.env.p_load_kw,
            self.env.p_pv_kw,
            self.env.grid_v_pu,
            p_set_manual=p_set_manual,
            q_set_manual=q_set_manual,
            sim_hour=sim_hour,
        )
        self.controller.enable_tou_charging = orig_tou
        self.controller.peak_threshold_kw = orig_peak

        # 3. Thực thi công suất qua PCS (xét máy cắt Pin, Ramp-rate, S_max, Interlock, Trip)
        if not self.battery_breaker_closed:
            self.pcs.p_ac_kw = 0.0
            self.pcs.q_ac_kvar = 0.0
            self.pcs.s_kva = 0.0
            self.pcs.status = "ISOLATED"
            p_dc_kw = 0.0
        else:
            is_interlocked = self.controller.interlock_charge or self.controller.interlock_discharge
            p_dc_kw = self.pcs.execute_pq(
                p_cmd, q_cmd, dt_sec, self.controller.emergency_trip, is_interlocked
            )

        # 4. Cập nhật trạng thái vật lý Pin (V_DC, I_DC, SOC, Nhiệt độ, SOH)
        self.battery.step(p_dc_kw, self.env.ambient_temp, dt_sec)

        # 5. Quét bảo vệ & cảnh báo dựa trên trạng thái vật lý thực tế sau bước step
        is_tripped, alarm_msg, alarm_code = self.controller.check_protection_and_alarms(
            self.battery.soc, self.battery.soh, self.battery.temp, self.battery.v_dc, self.battery.i_dc
        )
        if is_tripped and self.pcs.status != "FAULT":
            p_dc_kw = self.pcs.execute_pq(0.0, 0.0, dt_sec, is_tripped=True, is_interlocked=True)

        # 6. Đo cân bằng công suất tại nút PCC (xét trạng thái máy cắt Hòa lưới)
        if not self.grid_breaker_closed:
            self.env.p_grid_kw = 0.0
            self.env.q_grid_kvar = 0.0
            unserved_kw = self.env.p_load_kw - self.env.p_pv_kw - self.pcs.p_ac_kw
            self.env.power_balance_error_kw = float(-unserved_kw)
        else:
            self.env.measure_pcc(self.pcs.p_ac_kw, self.pcs.q_ac_kvar)

        # Ghi chú trạng thái máy cắt thiết bị vào chuỗi cảnh báo để SCADA hiển thị trực quan
        status_notes = []
        if not self.battery_breaker_closed:
            status_notes.append("PIN ĐÃ CẮT CÁCH LY (DC BREAKER OPEN)")
        if not self.grid_breaker_closed:
            status_notes.append("CẮT HÒA LƯỚI (ISLANDED MODE)")
        if status_notes:
            prefix = " | ".join(status_notes)
            alarm_msg = prefix if alarm_msg == "NORMAL" else f"{prefix} | {alarm_msg}"

        return {
            "soc_prev": soc_prev,
            "p_cmd_kw": p_cmd,
            "q_cmd_kvar": q_cmd,
            "p_dc_kw": p_dc_kw,
            "is_tripped": is_tripped,
            "alarm_msg": alarm_msg,
            "alarm_code": alarm_code,
        }
