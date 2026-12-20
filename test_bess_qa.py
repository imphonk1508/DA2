"""
Bộ kiểm thử tự động (Automated QA Test Suite) cho hệ thống Digital Twin BESS.
Chạy trực tiếp bằng:
    python -m unittest -v test_bess_qa.py
hoặc:
    pytest -v test_bess_qa.py
"""

import os
import tempfile
import unittest
import numpy as np

from bess_model import SimulationConfig
from bess_simulator import BESSSimulator
from bess_ai_engine import BESSAIEngine
from scada_auth import authenticate, is_admin, log_audit_event, read_audit_log
from sim_verification_and_plots import run_simulation_and_verify


class TestBESSQAScenarios(unittest.TestCase):
    def test_scenario_1_deep_discharge(self):
        sim = BESSSimulator()
        sim.apply_scenario("SCENARIO_1_DEEP_DISCHARGE")
        res = sim.step(sim_hour=20.0, scenario="SCENARIO_1_DEEP_DISCHARGE", deterministic=True)

        self.assertEqual(res["alarm_code"], 1)
        self.assertTrue(sim.controller.interlock_discharge)
        self.assertAlmostEqual(sim.pcs.p_ac_kw, 0.0, places=3)
        self.assertLess(sim.battery.soc, sim.limits.soc_min)

    def test_scenario_2_dc_undervoltage_and_holdoff(self):
        sim = BESSSimulator()
        sim.apply_scenario("SCENARIO_2_DC_UNDERVOLTAGE")

        res0 = sim.step(sim_hour=12.0, scenario="SCENARIO_2_DC_UNDERVOLTAGE", deterministic=True)
        self.assertEqual(res0["alarm_code"], 1)
        self.assertTrue(sim.controller.interlock_discharge)
        self.assertFalse(res0["is_tripped"])
        self.assertLess(sim.battery.v_dc, sim.limits.v_dc_min)
        self.assertGreater(sim.battery.soc, sim.limits.soc_min)

        # Bước kế tiếp: Fast Ramp-Down về 0 kW và giữ khóa Hold-off chống chattering
        res1 = sim.step(sim_hour=12.03, scenario="SCENARIO_2_DC_UNDERVOLTAGE", deterministic=True)
        self.assertAlmostEqual(sim.pcs.p_ac_kw, 0.0, places=3)
        self.assertTrue(sim.controller.interlock_discharge)
        self.assertEqual(res1["alarm_code"], 1)

    def test_scenario_3_thermal_runaway_latch_and_reset(self):
        sim = BESSSimulator()
        sim.apply_scenario("SCENARIO_3_THERMAL_RUNAWAY")

        # t=0: Đang ở vùng Soft Derating (45-55°C)
        res0 = sim.step(sim_hour=14.0, scenario="SCENARIO_3_THERMAL_RUNAWAY", deterministic=True)
        self.assertEqual(res0["alarm_code"], 3)
        self.assertFalse(res0["is_tripped"])

        # t=1: Vượt 55°C -> Latched Emergency Trip, cắt tức thời P=0, Q=0
        res1 = sim.step(sim_hour=14.03, scenario="SCENARIO_3_THERMAL_RUNAWAY", deterministic=True)
        self.assertTrue(res1["is_tripped"])
        self.assertEqual(res1["alarm_code"], 4)
        self.assertEqual(sim.pcs.status, "FAULT")
        self.assertAlmostEqual(sim.pcs.p_ac_kw, 0.0, places=3)
        self.assertAlmostEqual(sim.pcs.q_ac_kvar, 0.0, places=3)

        # Từ chối Reset Trip khi nhiệt độ vẫn >= 50°C
        self.assertFalse(sim.controller.reset_trip(sim.battery.temp))
        self.assertTrue(sim.controller.emergency_trip)

        # Sau khi sửa HVAC hạ nhiệt < 50°C -> Reset thành công
        sim.repair_hvac(cooled_temp_c=46.0)
        self.assertTrue(sim.controller.reset_trip(sim.battery.temp))
        self.assertFalse(sim.controller.emergency_trip)

    def test_scenario_4_overload_grid_sag_p_priority(self):
        sim = BESSSimulator()
        sim.apply_scenario("SCENARIO_4_OVERLOAD_GRID_SAG")
        sim.step(sim_hour=19.0, scenario="SCENARIO_4_OVERLOAD_GRID_SAG", deterministic=True)

        self.assertAlmostEqual(sim.pcs.p_ac_kw, 200.0, places=2)
        self.assertAlmostEqual(sim.pcs.q_ac_kvar, 150.0, places=2)
        self.assertAlmostEqual(sim.pcs.s_kva, 250.0, places=2)

    def test_scenario_5_dc_overvoltage_before_soc_max(self):
        sim = BESSSimulator()
        sim.apply_scenario("SCENARIO_5_DC_OVERVOLTAGE")

        res0 = sim.step(sim_hour=12.0, scenario="SCENARIO_5_DC_OVERVOLTAGE", deterministic=True)
        self.assertEqual(res0["alarm_code"], 2)
        self.assertTrue(sim.controller.interlock_charge)
        self.assertGreater(sim.battery.v_dc, sim.limits.v_dc_max)
        self.assertLess(sim.battery.soc, sim.limits.soc_max)

        # Bước kế tiếp: Fast Ramp-Down về 0 kW và giữ khóa
        sim.step(sim_hour=12.03, scenario="SCENARIO_5_DC_OVERVOLTAGE", deterministic=True)
        self.assertAlmostEqual(sim.pcs.p_ac_kw, 0.0, places=3)
        self.assertTrue(sim.controller.interlock_charge)

    def test_scenario_6_cloud_transient_ramp_rate(self):
        sim = BESSSimulator()
        sim.apply_scenario("SCENARIO_6_CLOUD_TRANSIENT")

        p_trace = []
        for i in range(4):
            sim.step(sim_hour=12.0 + i * (2.0 / 60.0), scenario="SCENARIO_6_CLOUD_TRANSIENT", deterministic=True)
            p_trace.append(round(sim.pcs.p_ac_kw, 2))

        # Từ -150 kW -> -30 -> +90 -> +165 kW (đúng giới hạn 60 kW/phút = 120 kW/bước 2 phút)
        self.assertEqual(p_trace, [-30.0, 90.0, 165.0, 165.0])

    def test_dc_auto_reclosing_lockout_after_3_attempts(self):
        sim = BESSSimulator(initial_soc=75.0)
        sim.battery.r_fault_adder_ohm = 0.35

        lockout_step = None
        for step_idx in range(30):
            res = sim.step(
                sim_hour=11.0 + step_idx * (2.0 / 60.0),
                scenario="SCENARIO_2_DC_UNDERVOLTAGE",
                deterministic=True,
            )
            if sim.controller.dc_lockout:
                lockout_step = step_idx
                self.assertTrue(res["is_tripped"])
                self.assertEqual(res["alarm_code"], 4)
                self.assertEqual(sim.pcs.status, "FAULT")
                break

        self.assertIsNotNone(lockout_step, "Phải kích hoạt DC Lockout sau 3 lần tự đóng lại thất bại")
        self.assertEqual(sim.controller._uv_trip_count, sim.controller.max_reclose_attempts)
        self.assertTrue(sim.controller.reset_trip(sim.battery.temp))
        self.assertFalse(sim.controller.dc_lockout)

    def test_tou_offpeak_charging_no_chattering(self):
        sim = BESSSimulator(
            initial_soc=50.0,
            enable_tou_charging=True,
            tou_target_soc=75.0,
            tou_charge_power_kw=85.0,
        )
        # Chạy suốt khung giờ thấp điểm 00:00 -> 05:00 (150 bước 2 phút)
        p_values = []
        for step_idx in range(150):
            sim_hour = (step_idx * SimulationConfig.SIM_DT_SEC) / 3600.0
            sim.step(sim_hour=sim_hour, scenario="NORMAL", deterministic=True)
            p_values.append(sim.pcs.p_ac_kw)

        # Trong khung giờ thấp điểm tuyệt đối không được xả ngược (p_ac_kw > 0)
        self.assertLessEqual(max(p_values), 0.0)
        # Phải sạc đạt ngưỡng mục tiêu ~75% và chuyển sang STANDBY (0 kW)
        self.assertGreaterEqual(sim.battery.soc, 74.5)
        self.assertAlmostEqual(p_values[-1], 0.0, places=3)

    def test_vv_math_conservation_and_peak_shaving(self):
        df_norm = run_simulation_and_verify(scenario="NORMAL", hours=22, initial_soc=45.0)
        self.assertLess(df_norm["P_Balance_Err_kW"].max(), 1e-9)
        self.assertLess(df_norm["SOC_Math_Err_pct"].max(), 1e-5)

        evening_grid = df_norm[(df_norm["Time_h"] >= 17.5) & (df_norm["Time_h"] <= 21.5)]["P_Grid_kW"].mean()
        self.assertAlmostEqual(evening_grid, 120.0, places=1)

    def test_battery_breaker_open_isolates_battery(self):
        sim = BESSSimulator(initial_soc=60.0)
        sim.battery_breaker_closed = False
        res = sim.step(sim_hour=19.5, scenario="NORMAL", deterministic=True)

        self.assertEqual(sim.pcs.status, "ISOLATED")
        self.assertAlmostEqual(sim.pcs.p_ac_kw, 0.0, places=3)
        self.assertAlmostEqual(sim.battery.i_dc, 0.0, places=3)
        self.assertIn("PIN ĐÃ CẮT CÁCH LY", res["alarm_msg"])

    def test_grid_breaker_open_islanded_mode(self):
        sim = BESSSimulator(initial_soc=70.0)
        sim.grid_breaker_closed = False
        res = sim.step(sim_hour=19.5, scenario="NORMAL", deterministic=True)

        self.assertAlmostEqual(sim.env.p_grid_kw, 0.0, places=3)
        self.assertGreater(sim.pcs.p_ac_kw, 0.0)  # BESS tự xả gánh phụ tải khi cắt hòa lưới
        self.assertIn("CẮT HÒA LƯỚI", res["alarm_msg"])

    def test_scada_auth_rbac_and_audit_log(self):
        admin_user = authenticate("admin", "admin123")
        viewer_user = authenticate("viewer", "viewer123")
        bad_user = authenticate("admin", "wrongpass")

        self.assertIsNotNone(admin_user)
        self.assertTrue(is_admin(admin_user["role"]))
        self.assertIsNotNone(viewer_user)
        self.assertFalse(is_admin(viewer_user["role"]))
        self.assertIsNone(bad_user)

        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = os.path.join(tmpdir, "audit.csv")
            log_audit_event("admin", "admin", "GRID_BREAKER", "CẮT hòa lưới", filepath=log_path)
            df_log = read_audit_log(limit=10, filepath=log_path)
            self.assertEqual(len(df_log), 1)
            self.assertEqual(df_log.iloc[0]["Action"], "GRID_BREAKER")

    def test_ai_engine_inference_and_3_layer_safety_guard(self):
        ai = BESSAIEngine()
        self.assertTrue(ai.is_loaded, "Model AI trong thư mục models/ phải được nạp thành công")

        # 1. Trạng thái vận hành bình thường -> AI trả về dự báo hợp lệ, không cắt oan
        res_ok = ai.infer({
            "Sim_Hour": 12.0,
            "P_PV_kW": 180.0,
            "P_Load_kW": 140.0,
            "P_BESS_kW": -40.0,
            "Q_BESS_kVAr": 0.0,
            "SOC": 65.0,
            "V_DC": 730.0,
            "I_DC": -52.0,
            "Temp_C": 31.0,
            "Grid_V_pu": 1.0,
            "Ambient_Temp_C": 30.0,
        })
        self.assertTrue(res_ok["ai_ready"])
        self.assertFalse(res_ok["preventive_shutdown"])
        self.assertGreater(res_ok["pred_load_30m_kw"], 50.0)
        self.assertGreater(res_ok["pred_pv_30m_kw"], 50.0)

        # 2. Kiểm tra hành vi AI Preventive Shutdown + yêu cầu Admin Reset trên BESSSimulator
        sim = BESSSimulator(initial_soc=65.0)
        sim.controller.trigger_ai_preventive_shutdown("Test nguy cơ quá nhiệt")
        self.assertTrue(sim.controller.emergency_trip)
        self.assertTrue(sim.controller.ai_preventive_trip)
        self.assertEqual(sim.controller.alarm_code, 4)
        self.assertTrue(sim.controller.reset_trip(45.0))
        self.assertFalse(sim.controller.emergency_trip)
        self.assertFalse(sim.controller.ai_preventive_trip)


if __name__ == "__main__":
    unittest.main(verbosity=2)
