"""
Script sinh bộ dữ liệu vận hành BESS quy mô lớn (chu kỳ 2 phút) phục vụ huấn luyện mô hình AI
(Dự báo phụ tải / PV / SOC hoặc Phát hiện bất thường) trong vài giây mà không cần chạy OPC UA Server.
"""

import argparse
from datetime import datetime, timedelta
import numpy as np
import pandas as pd

from bess_model import SimulationConfig
from bess_simulator import BESSSimulator


def generate_dataset(
    days: int = 30,
    dt_sec: float = SimulationConfig.SIM_DT_SEC,
    output_csv: str = "bess_ai_dataset.csv",
    seed: int = 42,
    include_fault_episodes: bool = True,
) -> pd.DataFrame:
    np.random.seed(seed)

    sim = BESSSimulator(
        enable_tou_charging=True,
        tou_target_soc=75.0,
        tou_charge_power_kw=85.0,
    )
    limits = sim.limits
    battery = sim.battery
    pcs = sim.pcs
    env = sim.env
    ctrl = sim.controller

    steps_per_day = int(86400 / dt_sec)
    total_steps = days * steps_per_day
    current_time = datetime(2026, 6, 1, 0, 0, 0)

    # Lên lịch đa dạng các đợt sự cố không chồng lấn để AI học đủ các lớp bất thường (Alarm_Code 1, 2, 3, 4)
    fault_schedule = {}
    if include_fault_episodes and days >= 3:
        rng = np.random.default_rng(seed + 1)
        fault_types = [
            "SCENARIO_2_DC_UNDERVOLTAGE",
            "SCENARIO_5_DC_OVERVOLTAGE",
            "SCENARIO_3_THERMAL_RUNAWAY",
            "SCENARIO_4_OVERLOAD_GRID_SAG",
            "SCENARIO_6_CLOUD_TRANSIENT",
        ]
        # Phân bổ đều các sự cố theo từng khung ngày (tránh chồng lấn, ~2-3 đợt mỗi loại trong 30 ngày)
        n_events = max(len(fault_types), (days // 2))
        slot_len = max(60, (total_steps - steps_per_day) // n_events)
        for idx_ev in range(n_events):
            f_type = fault_types[idx_ev % len(fault_types)]
            slot_start = (steps_per_day // 2) + idx_ev * slot_len
            max_offset = max(1, slot_len - 45)
            start_step = int(slot_start + rng.integers(0, max_offset))
            duration = int(rng.integers(14, 26))  # 28 - 52 phút
            for s in range(start_step, min(total_steps, start_step + duration)):
                fault_schedule[s] = f_type

    rows = []
    for step in range(total_steps):
        sim_hour = current_time.hour + current_time.minute / 60.0
        scenario = fault_schedule.get(step, "NORMAL")

        # Áp dụng điều kiện lỗi vật lý tương ứng từng kịch bản sự cố, tự khôi phục khi về NORMAL
        battery.r_fault_adder_ohm = 0.0
        battery.q_fault_heat_w = 0.0
        battery.h_cooling_w_per_c = battery.h_cooling_nominal

        if scenario == "SCENARIO_3_THERMAL_RUNAWAY":
            battery.h_cooling_w_per_c = 5.0
            battery.q_fault_heat_w = 2400.0
        elif scenario == "SCENARIO_2_DC_UNDERVOLTAGE":
            battery.r_fault_adder_ohm = 0.35
        elif scenario == "SCENARIO_5_DC_OVERVOLTAGE":
            battery.r_fault_adder_ohm = 0.45
        else:
            if ctrl.emergency_trip and battery.temp < (limits.temp_critical - ctrl.safe_reset_temp_margin):
                ctrl.reset_trip(battery.temp)

        step_res = sim.step(
            sim_hour=sim_hour,
            dt_sec=dt_sec,
            scenario=scenario,
            deterministic=False,
        )
        alarm_code = step_res["alarm_code"]
        alarm_msg = step_res["alarm_msg"]

        rows.append([
            current_time.strftime("%Y-%m-%d %H:%M:%S"),
            round(sim_hour, 2),
            scenario,
            ctrl.mode,
            round(env.p_pv_kw, 2),
            round(env.p_load_kw, 2),
            round(env.p_grid_kw, 2),
            round(pcs.p_ac_kw, 2),
            round(pcs.q_ac_kvar, 2),
            round(battery.soc, 2),
            round(battery.soh, 4),
            round(battery.v_dc, 2),
            round(battery.i_dc, 2),
            round(battery.temp, 2),
            alarm_code,
            alarm_msg,
            round(env.grid_v_pu, 4),
            round(env.ambient_temp, 2),
        ])

        current_time += timedelta(seconds=dt_sec)

    columns = [
        "Timestamp", "Sim_Hour", "Scenario", "Mode",
        "P_PV_kW", "P_Load_kW", "P_Grid_kW", "P_BESS_kW", "Q_BESS_kVAr",
        "SOC", "SOH", "V_DC", "I_DC", "Temp_C",
        "Alarm_Code", "Alarm_Message", "Grid_V_pu", "Ambient_Temp_C",
    ]
    df = pd.DataFrame(rows, columns=columns)
    df.to_csv(output_csv, index=False, encoding="utf-8")
    return df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sinh bộ dữ liệu BESS chu kỳ 2 phút cho huấn luyện AI")
    parser.add_argument("--days", type=int, default=30, help="Số ngày mô phỏng (mặc định: 30 ngày = 21,600 mẫu)")
    parser.add_argument("--output", type=str, default="bess_ai_dataset.csv", help="Tên file CSV đầu ra")
    parser.add_argument("--seed", type=int, default=42, help="Random seed để tái lập dữ liệu")
    parser.add_argument("--no-faults", action="store_true", help="Chỉ sinh dữ liệu NORMAL không chèn sự cố")
    args = parser.parse_args()

    df_out = generate_dataset(
        days=args.days,
        dt_sec=SimulationConfig.SIM_DT_SEC,
        output_csv=args.output,
        seed=args.seed,
        include_fault_episodes=not args.no_faults,
    )
    print(f"Đã sinh thành công {len(df_out):,} bản ghi ({args.days} ngày, chu kỳ 2 phút) -> {args.output}")
    print("Phân bố Alarm_Code:")
    print(df_out["Alarm_Code"].value_counts().sort_index())
