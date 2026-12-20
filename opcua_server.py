import asyncio
import csv
from datetime import datetime, timedelta
import numpy as np
from asyncua import Server
from bess_model import SimulationConfig
from bess_simulator import BESSSimulator, apply_scenario_initial_conditions
from bess_ai_engine import BESSAIEngine


def flush_csv_buffer(filename: str, rows: list):
    if not rows:
        return
    with open(filename, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerows(rows)


async def main():
    sim = BESSSimulator(enable_tou_charging=True, tou_target_soc=75.0, tou_charge_power_kw=85.0)
    battery = sim.battery
    pcs = sim.pcs
    env_meter = sim.env
    controller = sim.controller
    ai_engine = BESSAIEngine()
    if ai_engine.is_loaded:
        print("=== AI ENGINE ĐÃ NẠP THÀNH CÔNG CÁC MÔ HÌNH TỪ models/ ===")
    else:
        print("=== CẢNH BÁO: CHƯA TÌM THẤY MODEL AI (hãy chạy python train_ai_models.py) ===")

    server = Server()
    await server.init()
    server.set_endpoint(SimulationConfig.OPCUA_ENDPOINT)
    server.set_server_name("BESS_Digital_Twin_OPCUA_Server")

    idx = await server.register_namespace(SimulationConfig.OPCUA_NAMESPACE)
    bess_obj = await server.nodes.objects.add_object(idx, "BESS_Station")

    # --- Khai báo các Tag đo lường ---
    tag_sim_time   = await bess_obj.add_variable(idx, "Sim_Time", "00:00")
    tag_soc        = await bess_obj.add_variable(idx, "SOC", battery.initial_soc)
    tag_soh        = await bess_obj.add_variable(idx, "SOH", battery.soh)
    tag_v_dc       = await bess_obj.add_variable(idx, "V_DC", battery.v_nominal)
    tag_i_dc       = await bess_obj.add_variable(idx, "I_DC", 0.0)
    tag_temp       = await bess_obj.add_variable(idx, "Temp", battery.temp)
    tag_p_ac       = await bess_obj.add_variable(idx, "P_AC_kW", 0.0)
    tag_q_ac       = await bess_obj.add_variable(idx, "Q_AC_kVAr", 0.0)
    tag_s_kva      = await bess_obj.add_variable(idx, "S_kVA", 0.0)
    tag_pcs_status = await bess_obj.add_variable(idx, "PCS_Status", "STANDBY")
    tag_p_pv       = await bess_obj.add_variable(idx, "P_PV_kW", 0.0)
    tag_p_load     = await bess_obj.add_variable(idx, "P_Load_kW", 0.0)
    tag_p_grid     = await bess_obj.add_variable(idx, "P_Grid_kW", 0.0)
    tag_grid_v_pu  = await bess_obj.add_variable(idx, "Grid_V_pu", 1.0)  # UPDATED: Hiển thị thêm điện áp lưới p.u
    tag_alarm_str  = await bess_obj.add_variable(idx, "Alarm_Message", "NORMAL")
    tag_alarm_code = await bess_obj.add_variable(idx, "Alarm_Code", 0)
    tag_ilock_chg  = await bess_obj.add_variable(idx, "Interlock_Charge", False)
    tag_ilock_dis  = await bess_obj.add_variable(idx, "Interlock_Discharge", False)

    # --- Các Tag KPI Năng lượng ---
    tag_e_charged    = await bess_obj.add_variable(idx, "KPI_Energy_Charged_kWh", 0.0)
    tag_e_discharged = await bess_obj.add_variable(idx, "KPI_Energy_Discharged_kWh", 0.0)
    tag_rte          = await bess_obj.add_variable(idx, "KPI_RoundTrip_Eff", 96.0)

    # --- Các Tag AI Giám sát, Dự báo 30 phút & Cảnh báo sớm ---
    tag_ai_pred_load = await bess_obj.add_variable(idx, "AI_Pred_Load_kW", 0.0)
    tag_ai_pred_pv   = await bess_obj.add_variable(idx, "AI_Pred_PV_kW", 0.0)
    tag_ai_fault_p   = await bess_obj.add_variable(idx, "AI_Fault_Prob_Pct", 0.0)
    tag_ai_action    = await bess_obj.add_variable(idx, "AI_Action", "NORMAL")
    tag_ai_msg       = await bess_obj.add_variable(idx, "AI_Advisory_Msg", "Đang khởi tạo AI...")

    # --- Các Tag Điều khiển & Nút nhấn Kịch bản từ SCADA (Cho phép Ghi - Dành cho Admin) ---
    tag_ctrl_mode      = await bess_obj.add_variable(idx, "Ctrl_Mode", "AUTO")
    tag_p_setpoint     = await bess_obj.add_variable(idx, "Ctrl_P_Setpoint_kW", 0.0)
    tag_q_setpoint     = await bess_obj.add_variable(idx, "Ctrl_Q_Setpoint_kVAr", 0.0)
    tag_grid_breaker   = await bess_obj.add_variable(idx, "Ctrl_Grid_Breaker", True)
    tag_batt_breaker   = await bess_obj.add_variable(idx, "Ctrl_Battery_Breaker", True)
    tag_peak_threshold = await bess_obj.add_variable(idx, "Ctrl_Peak_Threshold_kW", float(controller.peak_threshold_kw))
    tag_tou_target_soc = await bess_obj.add_variable(idx, "Ctrl_TOU_Target_SOC", float(controller.tou_target_soc))
    tag_sim_dt_sec     = await bess_obj.add_variable(idx, "Ctrl_Sim_Dt_Sec", float(SimulationConfig.SIM_DT_SEC))
    tag_scenario       = await bess_obj.add_variable(idx, "Sim_Scenario", "NORMAL")
    tag_trigger_init   = await bess_obj.add_variable(idx, "Trigger_Scenario_Init", False)
    tag_reset_trip     = await bess_obj.add_variable(idx, "Ctrl_Reset_Trip", False)
    tag_repair_hvac    = await bess_obj.add_variable(idx, "Ctrl_Repair_Cooling", False)

    for writable_tag in [
        tag_ctrl_mode, tag_p_setpoint, tag_q_setpoint,
        tag_grid_breaker, tag_batt_breaker, tag_peak_threshold, tag_tou_target_soc,
        tag_sim_dt_sec, tag_scenario, tag_trigger_init, tag_reset_trip, tag_repair_hvac
    ]:
        await writable_tag.set_writable()

    with open(SimulationConfig.CSV_FILENAME, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "Timestamp", "Sim_Hour", "Scenario", "Mode", "P_PV_kW", "P_Load_kW", "P_Grid_kW",
            "P_BESS_kW", "Q_BESS_kVAr", "SOC", "SOH", "V_DC", "I_DC", "Temp_C", "Alarm_Code", "Alarm_Message"
        ])

    sim_dt_sec = SimulationConfig.SIM_DT_SEC
    current_sim_time = datetime(2026, 6, 1, 8, 0, 0)
    total_charged_kwh = 0.1
    total_discharged_kwh = 0.096
    log_buffer = []
    reset_feedback_msg = ""
    feedback_ttl = 0

    print(f"=== OPC UA SERVER ĐÃ KHỞI ĐỘNG TẠI: {SimulationConfig.OPCUA_ENDPOINT} ===")

    async with server:
        try:
            while True:
                ctrl_mode = await tag_ctrl_mode.get_value()
                p_set = await tag_p_setpoint.get_value()
                q_set = await tag_q_setpoint.get_value()
                grid_breaker = bool(await tag_grid_breaker.get_value())
                batt_breaker = bool(await tag_batt_breaker.get_value())
                peak_threshold = float(await tag_peak_threshold.get_value())
                tou_target = float(await tag_tou_target_soc.get_value())
                sim_dt_sec = float(np.clip(await tag_sim_dt_sec.get_value(), 1.0, 120.0))
                scenario = await tag_scenario.get_value()
                trigger_init = await tag_trigger_init.get_value()
                reset_trip = await tag_reset_trip.get_value()
                repair_hvac = await tag_repair_hvac.get_value()

                # 1. Xử lý khi người dùng bấm nút kích hoạt Kịch bản thử nghiệm trên SCADA
                if trigger_init:
                    sim.apply_scenario(scenario)
                    ai_engine.reset_history()
                    ctrl_mode = controller.mode
                    grid_breaker = sim.grid_breaker_closed
                    batt_breaker = sim.battery_breaker_closed
                    await tag_ctrl_mode.write_value(controller.mode)
                    await tag_grid_breaker.write_value(True)
                    await tag_batt_breaker.write_value(True)
                    total_charged_kwh = 0.1
                    total_discharged_kwh = 0.096
                    reset_feedback_msg = ""
                    feedback_ttl = 0
                    await tag_trigger_init.write_value(False)

                # Đồng bộ công tắc đóng/cắt thiết bị và ngưỡng vận hành từ Admin
                sim.grid_breaker_closed = grid_breaker
                sim.battery_breaker_closed = batt_breaker
                controller.peak_threshold_kw = float(np.clip(peak_threshold, 0.0, 400.0))
                controller.tou_target_soc = float(np.clip(tou_target, 20.0, 90.0))

                # 2. Xử lý nút Sửa chữa HVAC / Làm mát cưỡng bức (Dành cho Kịch bản 3)
                if repair_hvac:
                    sim.repair_hvac(cooled_temp_c=46.0)
                    reset_feedback_msg = " [ĐÃ BẬT QUẠT HVAC DỰ PHÒNG - NHIỆT ĐỘ HẠ XUỐNG < 50°C]"
                    feedback_ttl = 5
                    await tag_repair_hvac.write_value(False)

                # 3. Xử lý nút Reset Trip chuẩn thực tế (Từ chối nếu nhiệt độ >= 50°C theo đúng Kịch bản 3)
                if reset_trip:
                    is_reset_ok = controller.reset_trip(battery.temp)
                    if is_reset_ok:
                        reset_feedback_msg = " [ĐÃ RESET TRIP THÀNH CÔNG!]"
                    else:
                        reset_feedback_msg = f" [TỪ CHỐI RESET TRIP: Nhiệt độ {battery.temp:.1f}°C vẫn >= 50°C!]"
                    feedback_ttl = 5
                    await tag_reset_trip.write_value(False)

                ai_closed_loop = (ctrl_mode == "AI-AUTO")
                controller.mode = "AUTO" if ai_closed_loop else ctrl_mode
                if not ai_closed_loop:
                    controller.ai_derate_factor = 1.0
                sim_hour = current_sim_time.hour + current_sim_time.minute / 60.0

                # Thực thi 1 bước mô phỏng vật lý - điều khiển - bảo vệ qua lõi BESSSimulator thống nhất
                step_res = sim.step(
                    sim_hour=sim_hour,
                    dt_sec=sim_dt_sec,
                    scenario=scenario,
                    deterministic=False,
                    p_set_manual=p_set,
                    q_set_manual=q_set,
                )
                alarm_msg = step_res["alarm_msg"]
                alarm_code = step_res["alarm_code"]

                # Suy luận AI thời gian thực (luôn chạy Advisory; nếu chế độ AI-AUTO thì tác động 3 lớp an toàn)
                ai_res = ai_engine.infer({
                    "Sim_Hour": sim_hour,
                    "P_PV_kW": env_meter.p_pv_kw,
                    "P_Load_kW": env_meter.p_load_kw,
                    "P_BESS_kW": pcs.p_ac_kw,
                    "Q_BESS_kVAr": pcs.q_ac_kvar,
                    "SOC": battery.soc,
                    "V_DC": battery.v_dc,
                    "I_DC": battery.i_dc,
                    "Temp_C": battery.temp,
                    "Grid_V_pu": env_meter.grid_v_pu,
                    "Ambient_Temp_C": env_meter.ambient_temp,
                }, dt_sec=sim_dt_sec)

                if ai_closed_loop and ai_res["ai_ready"]:
                    # Tối ưu mục tiêu sạc TOU thích nghi thời tiết (nắng vs mưa dầm)
                    controller.tou_target_soc = ai_res["recommended_tou_soc"]
                    await tag_tou_target_soc.write_value(float(controller.tou_target_soc))
                    # Giảm tải mềm phòng ngừa (Predictive Pre-Derating)
                    controller.ai_derate_factor = ai_res["derate_factor"]
                    # Ngắt phòng ngừa sớm (chỉ khi AI >= 90% + có xác nhận vật lý)
                    if ai_res["preventive_shutdown"] and not controller.emergency_trip:
                        controller.trigger_ai_preventive_shutdown(ai_res["advisory_msg"])
                        pcs.execute_pq(0.0, 0.0, sim_dt_sec, is_tripped=True, is_interlocked=True)
                        env_meter.measure_pcc(pcs.p_ac_kw, pcs.q_ac_kvar)
                        alarm_msg = controller.alarm_status
                        alarm_code = controller.alarm_code

                if feedback_ttl > 0 and reset_feedback_msg:
                    alarm_msg = alarm_msg + reset_feedback_msg
                    feedback_ttl -= 1
                    if feedback_ttl == 0:
                        reset_feedback_msg = ""

                # Bước D: Tính KPI (Hiệu suất chu kỳ RTE cân bằng cả pha sạc lẫn pha xả)
                dt_hours = sim_dt_sec / 3600.0
                if pcs.p_ac_kw < 0:
                    total_charged_kwh += abs(pcs.p_ac_kw) * dt_hours
                elif pcs.p_ac_kw > 0:
                    total_discharged_kwh += pcs.p_ac_kw * dt_hours

                delta_stored_kwh = (
                    ((battery.soc - battery.initial_soc) / 100.0)
                    * battery.e_nominal_kwh
                    * (battery.soh / 100.0)
                )
                if delta_stored_kwh >= 0.0:
                    effective_output_kwh = total_discharged_kwh + delta_stored_kwh
                    effective_input_kwh = max(0.1, total_charged_kwh)
                else:
                    effective_output_kwh = total_discharged_kwh
                    effective_input_kwh = max(0.1, total_charged_kwh + abs(delta_stored_kwh))
                rte_kpi = float(np.clip((effective_output_kwh / effective_input_kwh) * 100.0, 0.0, 99.9))

                # Bước E: Ghi lên OPC UA
                await tag_sim_time.write_value(current_sim_time.strftime("%Y-%m-%d %H:%M"))
                await tag_soc.write_value(round(battery.soc, 2))
                await tag_soh.write_value(round(battery.soh, 4))
                await tag_v_dc.write_value(round(battery.v_dc, 2))
                await tag_i_dc.write_value(round(battery.i_dc, 2))
                await tag_temp.write_value(round(battery.temp, 2))
                await tag_p_ac.write_value(round(pcs.p_ac_kw, 2))
                await tag_q_ac.write_value(round(pcs.q_ac_kvar, 2))
                await tag_s_kva.write_value(round(pcs.s_kva, 2))
                await tag_pcs_status.write_value(pcs.status)
                await tag_p_pv.write_value(round(env_meter.p_pv_kw, 2))
                await tag_p_load.write_value(round(env_meter.p_load_kw, 2))
                await tag_p_grid.write_value(round(env_meter.p_grid_kw, 2))
                await tag_grid_v_pu.write_value(round(env_meter.grid_v_pu, 3))
                await tag_alarm_str.write_value(alarm_msg)
                await tag_alarm_code.write_value(alarm_code)
                await tag_ilock_chg.write_value(controller.interlock_charge)
                await tag_ilock_dis.write_value(controller.interlock_discharge)
                await tag_e_charged.write_value(round(total_charged_kwh, 2))
                await tag_e_discharged.write_value(round(total_discharged_kwh, 2))
                await tag_rte.write_value(round(rte_kpi, 2))
                await tag_ai_pred_load.write_value(ai_res["pred_load_30m_kw"])
                await tag_ai_pred_pv.write_value(ai_res["pred_pv_30m_kw"])
                await tag_ai_fault_p.write_value(ai_res["fault_prob_pct"])
                await tag_ai_action.write_value(ai_res["ai_action"])
                await tag_ai_msg.write_value(ai_res["advisory_msg"])

                log_buffer.append([
                    current_sim_time.strftime("%Y-%m-%d %H:%M:%S"), round(sim_hour, 2), scenario, controller.mode,
                    round(env_meter.p_pv_kw, 2), round(env_meter.p_load_kw, 2), round(env_meter.p_grid_kw, 2),
                    round(pcs.p_ac_kw, 2), round(pcs.q_ac_kvar, 2), round(battery.soc, 2),
                    round(battery.soh, 4), round(battery.v_dc, 2), round(battery.i_dc, 2),
                    round(battery.temp, 2), alarm_code, alarm_msg
                ])

                if len(log_buffer) >= SimulationConfig.LOG_BUFFER_SIZE:
                    rows_to_write = log_buffer.copy()
                    log_buffer.clear()
                    await asyncio.to_thread(flush_csv_buffer, SimulationConfig.CSV_FILENAME, rows_to_write)

                current_sim_time += timedelta(seconds=sim_dt_sec)
                await asyncio.sleep(SimulationConfig.SERVER_SLEEP_SEC)
        finally:
            if log_buffer:
                await asyncio.to_thread(flush_csv_buffer, SimulationConfig.CSV_FILENAME, log_buffer)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Đã nhận lệnh dừng. OPC UA Server tắt an toàn.")