import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from bess_model import SimulationConfig
from bess_simulator import BESSSimulator

def run_simulation_and_verify(scenario="NORMAL", hours=24, dt_sec=SimulationConfig.SIM_DT_SEC, initial_soc=50.0):
    sim = BESSSimulator(initial_soc=initial_soc, peak_threshold_kw=120.0, enable_tou_charging=False)
    battery = sim.battery
    pcs = sim.pcs
    env = sim.env
    ctrl = sim.controller

    steps = int((hours * 3600.0) / dt_sec)
    records = []

    for step_idx in range(steps):
        sim_hour = 6.0 + (step_idx * dt_sec) / 3600.0  # Bắt đầu từ 06:00 sáng
        hour_of_day = sim_hour % 24.0

        step_res = sim.step(
            sim_hour=hour_of_day,
            dt_sec=dt_sec,
            scenario=scenario,
            deterministic=True,
            allow_tou_in_normal=False,
        )
        soc_prev = step_res["soc_prev"]
        p_dc_kw = step_res["p_dc_kw"]

        # Kiểm chứng toán học (V&V) tại mỗi bước thời gian:
        # 1. Sai số cân bằng công suất nút PCC: P_Grid + P_PV + P_BESS_AC - P_Load = 0
        p_balance_err = abs(env.power_balance_error_kw)
        
        # 2. Sai số phương trình Đếm Coulomb: SOC_calc = SOC_prev - (I_DC * dt / (3600 * C_actual)) * 100
        c_actual = battery.c_nominal_ah * (battery.soh / 100.0)
        expected_soc = np.clip(soc_prev - (battery.i_dc * (dt_sec / 3600.0) / c_actual) * 100.0, 0.0, 100.0)
        soc_math_err = abs(battery.soc - expected_soc)

        records.append({
            "Time_h": sim_hour,
            "Hour_of_Day": hour_of_day,
            "P_PV_kW": env.p_pv_kw,
            "P_Load_kW": env.p_load_kw,
            "P_BESS_AC_kW": pcs.p_ac_kw,
            "P_BESS_DC_kW": p_dc_kw,
            "P_Grid_kW": env.p_grid_kw,
            "SOC_pct": battery.soc,
            "SOH_pct": battery.soh,
            "V_DC_V": battery.v_dc,
            "I_DC_A": battery.i_dc,
            "Temp_C": battery.temp,
            "Interlock_Dis": ctrl.interlock_discharge,
            "Interlock_Chg": ctrl.interlock_charge,
            "P_Balance_Err_kW": p_balance_err,
            "SOC_Math_Err_pct": soc_math_err
        })

    return pd.DataFrame(records)

if __name__ == "__main__":
    # 1. Chạy kịch bản chuẩn 22h (06:00 sáng hôm trước đến 04:00 sáng hôm sau), chu kỳ 2 phút
    df_norm = run_simulation_and_verify(scenario="NORMAL", hours=22, dt_sec=SimulationConfig.SIM_DT_SEC, initial_soc=45.0)
    
    # 2. Chạy kịch bản Quá tải 500kW + Sụt áp 0.85 p.u kiểm chứng giới hạn công suất PCS (P_max = 200 kW, S_max = 250 kVA)
    df_over = run_simulation_and_verify(scenario="SCENARIO_4_OVERLOAD_GRID_SAG", hours=16, dt_sec=SimulationConfig.SIM_DT_SEC, initial_soc=85.0)

    print("======================================================================")
    print("BẢNG KIỂM CHỨNG MÔ HÌNH TOÁN HỌC (VERIFICATION & VALIDATION REPORT)")
    print("======================================================================")
    print(f"1. Sai số cân bằng công suất tối đa |P_Grid + P_PV + P_BESS - P_Load|: {df_norm['P_Balance_Err_kW'].max():.2e} kW (Chuẩn: 0.00 kW)")
    print(f"2. Sai số tích phân Coulomb SOC tối đa:                               {df_norm['SOC_Math_Err_pct'].max():.2e} %  (Chuẩn: 0.00 %)")
    print(f"3. Công suất Lưới PCC lúc cắt đỉnh (17:30 - 21:30):                    {df_norm[(df_norm['Time_h']>=17.5) & (df_norm['Time_h']<=21.5)]['P_Grid_kW'].mean():.2f} kW (Mục tiêu: 120.00 kW)")
    print(f"4. Ngưỡng SOC đáy khi kích hoạt Hard Interlock:                        {df_norm['SOC_pct'].min():.2f} %  (Giới hạn cài đặt: 10.00 %)")
    print(f"5. Công suất BESS cực đại khi Phụ tải vượt ngưỡng (Kịch bản Quá tải):  {df_over['P_BESS_AC_kW'].max():.2f} kW (Giới hạn PCS P_max: 200.00 kW)")
    print("======================================================================")

    # Xuất Đồ thị 1: Chu kỳ 22h Vận hành tiêu chuẩn (PV, Load, BESS, Grid, SOC)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
    ax1.plot(df_norm["Time_h"], df_norm["P_PV_kW"], label="PV Power ($P_{PV}$)", color="#F59E0B", linewidth=2)
    ax1.plot(df_norm["Time_h"], df_norm["P_Load_kW"], label="Load Power ($P_{Load}$)", color="#EF4444", linewidth=2)
    ax1.plot(df_norm["Time_h"], df_norm["P_BESS_AC_kW"], label="BESS Power ($P_{BESS,AC}$)", color="#3B82F6", linewidth=2)
    ax1.plot(df_norm["Time_h"], df_norm["P_Grid_kW"], label="Grid Power ($P_{Grid}$)", color="#10B981", linewidth=2.2, linestyle="--")
    ax1.axhline(120.0, color="gray", linestyle=":", label="Peak Shaving Threshold (120 kW)")
    ax1.axhline(0.0, color="black", linewidth=0.8)
    ax1.set_ylabel("Power [kW]")
    ax1.set_title("a) Phối hợp Công suất PV - Load - BESS - Grid và Cắt đỉnh 120 kW")
    ax1.legend(loc="upper left", ncol=3, fontsize=9)
    ax1.grid(True, alpha=0.3)

    ax2.plot(df_norm["Time_h"], df_norm["SOC_pct"], label="State of Charge ($SOC$)", color="#16A34A", linewidth=2.5)
    ax2.axhline(90.0, color="#DC2626", linestyle="--", linewidth=1, label="SOC Max Interlock (90%)")
    ax2.axhline(15.0, color="#D97706", linestyle="-.", linewidth=1, label="Soft Derating Start (15%)")
    ax2.axhline(10.0, color="#DC2626", linestyle=":", linewidth=1.2, label="SOC Min Interlock (10%)")
    ax2.set_xlabel("Thời gian mô phỏng [Giờ trong ngày - Bắt đầu từ 06:00 sáng]")
    ax2.set_ylabel("SOC [%]")
    ax2.set_ylim(0, 100)
    ax2.set_title("b) Đáp ứng Trạng thái Sạc (SOC), Giảm tải mềm (15% -> 10%) và Khóa liên động (Interlock)")
    ax2.legend(loc="upper right", ncol=2, fontsize=9)
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig("fig_24h_normal_operation.png", dpi=300)
    print("-> Đã xuất đồ thị chuẩn báo cáo: fig_24h_normal_operation.png")