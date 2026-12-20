"""
Bộ máy AI Thời gian thực (BESS AI Engine) theo kiến trúc An toàn 3 Lớp (Defense-in-Depth):
  - Tầng 1: Dự báo ngắn hạn Phụ tải (P_Load) & Solar PV (P_PV) trước 30 phút.
  - Tầng 2: Cảnh báo sớm sự cố (Early Warning 16 phút trước) & phân loại lỗi (Alarm Code 0-4).
  - Tầng 3: Tác động thông minh có khóa an toàn vật lý (Physics-Informed Safety Guard):
      * 40% <= Prob < 70% : Cảnh báo sớm (Advisory).
      * 70% <= Prob < 90% : Tự động giảm tải mềm phòng ngừa (Predictive Pre-Derating 65%).
      * Prob >= 90% + Xác nhận vật lý (Temp >= 48°C & dT/dt >= 0.8°C/2p, hoặc V_DC sát biên):
                            Kích hoạt Ngắt phòng ngừa sớm (AI Preventive Shutdown - yêu cầu Admin Reset).
      * Tối ưu sạc TOU ban đêm (Adaptive TOU Target SOC: 55% ngày nắng -> 85% ngày mưa dầm).
"""

import os
from collections import deque
import numpy as np
import pandas as pd
import joblib

MODELS_DIR = "models"
FAULT_EW_MODEL_PATH = os.path.join(MODELS_DIR, "ai_fault_early_warning.joblib")
FAULT_TYPE_MODEL_PATH = os.path.join(MODELS_DIR, "ai_fault_classifier.joblib")
FORECAST_MODEL_PATH = os.path.join(MODELS_DIR, "ai_load_pv_forecaster.joblib")

AI_FEATURE_COLS = [
    "P_PV_kW",
    "P_Load_kW",
    "P_BESS_kW",
    "Q_BESS_kVAr",
    "SOC",
    "V_DC",
    "I_DC",
    "Temp_C",
    "Grid_V_pu",
    "Ambient_Temp_C",
    "hour_sin",
    "hour_cos",
    "temp_delta_1",
    "v_dc_delta_1",
    "p_pv_lag5",
    "p_load_lag5",
    "p_pv_roll15",
    "p_load_roll15",
    "r_est_ohm",
]

FAULT_CLASS_LABELS = {
    0: "Bình thường (Normal)",
    1: "Nguy cơ Cạn pin / Sụt áp DC",
    2: "Nguy cơ Pin đầy / Quá áp DC",
    3: "Nguy cơ Quá nhiệt (Derating)",
    4: "Nguy cơ Cháy nổ / Trip-Lockout",
}


def build_features_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Tạo bảng 19 đặc trưng vật lý & chuỗi thời gian dùng chung cho cả lúc huấn luyện (train)
    lẫn suy luận thời gian thực (online inference) để tránh lệch phân bố (train/serving skew).
    """
    feat = pd.DataFrame(index=df.index)
    for col in [
        "P_PV_kW", "P_Load_kW", "P_BESS_kW", "Q_BESS_kVAr",
        "SOC", "V_DC", "I_DC", "Temp_C", "Grid_V_pu", "Ambient_Temp_C"
    ]:
        feat[col] = df[col].astype(float)

    rad = 2.0 * np.pi * (df["Sim_Hour"].astype(float) / 24.0)
    feat["hour_sin"] = np.sin(rad)
    feat["hour_cos"] = np.cos(rad)
    feat["temp_delta_1"] = feat["Temp_C"].diff().fillna(0.0)
    feat["v_dc_delta_1"] = feat["V_DC"].diff().fillna(0.0)
    feat["p_pv_lag5"] = feat["P_PV_kW"].shift(5).bfill()
    feat["p_load_lag5"] = feat["P_Load_kW"].shift(5).bfill()
    feat["p_pv_roll15"] = feat["P_PV_kW"].rolling(window=15, min_periods=1).mean()
    feat["p_load_roll15"] = feat["P_Load_kW"].rolling(window=15, min_periods=1).mean()
    feat["r_est_ohm"] = np.abs(720.0 - feat["V_DC"]) / np.maximum(np.abs(feat["I_DC"]), 10.0)
    return feat[AI_FEATURE_COLS]


class BESSAIEngine:
    """
    Engine suy luận AI trực tuyến nạp các model từ thư mục models/ và duy trì cửa sổ trượt 15 bước.
    """
    def __init__(self, models_dir: str = MODELS_DIR):
        self.models_dir = models_dir
        self.ew_model = None
        self.type_model = None
        self.load_model = None
        self.pv_model = None
        self.is_loaded = False

        self.history = deque(maxlen=20)
        self._recent_day_pv_peak = 160.0  # Theo dõi đỉnh PV ngày gần nhất để AI thích nghi TOU (mưa vs nắng)
        self._current_day_pv_max = 0.0
        self._last_sim_hour = -1.0

        self.load_models()

    def load_models(self) -> bool:
        ew_path = os.path.join(self.models_dir, "ai_fault_early_warning.joblib")
        type_path = os.path.join(self.models_dir, "ai_fault_classifier.joblib")
        fc_path = os.path.join(self.models_dir, "ai_load_pv_forecaster.joblib")

        if os.path.exists(ew_path) and os.path.exists(type_path) and os.path.exists(fc_path):
            self.ew_model = joblib.load(ew_path)
            self.type_model = joblib.load(type_path)
            fc_bundle = joblib.load(fc_path)
            self.load_model = fc_bundle["load_model"]
            self.pv_model = fc_bundle["pv_model"]
            self.is_loaded = True
            return True
        self.is_loaded = False
        return False

    def reset_history(self):
        self.history.clear()

    def _compute_single_feature_row(self, rec: dict, dt_sec: float = 120.0) -> tuple:
        self.history.append(rec)
        hist_list = list(self.history)

        prev = hist_list[-2] if len(hist_list) >= 2 else rec
        lag5 = hist_list[-6] if len(hist_list) >= 6 else hist_list[0]
        win15 = hist_list[-15:]

        rad = 2.0 * np.pi * (float(rec["Sim_Hour"]) / 24.0)
        # Quy đổi tốc độ biến thiên dT/dt và dV/dt về chuẩn bước 120s (2 phút)
        # giúp AI giữ nguyên độ chính xác dù người dùng giảm tốc độ mô phỏng xuống 30x, 10x hoặc 1x!
        scale_to_120s = 120.0 / max(float(dt_sec), 1.0)
        temp_delta_1 = (float(rec["Temp_C"]) - float(prev["Temp_C"])) * scale_to_120s
        v_dc_delta_1 = (float(rec["V_DC"]) - float(prev["V_DC"])) * scale_to_120s
        p_pv_roll15 = float(np.mean([r["P_PV_kW"] for r in win15]))
        p_load_roll15 = float(np.mean([r["P_Load_kW"] for r in win15]))
        r_est_ohm = abs(720.0 - float(rec["V_DC"])) / max(abs(float(rec["I_DC"])), 10.0)

        row = {
            "P_PV_kW": float(rec["P_PV_kW"]),
            "P_Load_kW": float(rec["P_Load_kW"]),
            "P_BESS_kW": float(rec["P_BESS_kW"]),
            "Q_BESS_kVAr": float(rec["Q_BESS_kVAr"]),
            "SOC": float(rec["SOC"]),
            "V_DC": float(rec["V_DC"]),
            "I_DC": float(rec["I_DC"]),
            "Temp_C": float(rec["Temp_C"]),
            "Grid_V_pu": float(rec["Grid_V_pu"]),
            "Ambient_Temp_C": float(rec["Ambient_Temp_C"]),
            "hour_sin": float(np.sin(rad)),
            "hour_cos": float(np.cos(rad)),
            "temp_delta_1": temp_delta_1,
            "v_dc_delta_1": v_dc_delta_1,
            "p_pv_lag5": float(lag5["P_PV_kW"]),
            "p_load_lag5": float(lag5["P_Load_kW"]),
            "p_pv_roll15": p_pv_roll15,
            "p_load_roll15": p_load_roll15,
            "r_est_ohm": r_est_ohm,
        }
        return pd.DataFrame([row], columns=AI_FEATURE_COLS), temp_delta_1

    def infer(self, rec: dict, dt_sec: float = 120.0) -> dict:
        """
        Thực thi suy luận AI thời gian thực và áp dụng logic An toàn 3 Lớp (Defense-in-Depth).
        """
        sim_hour = float(rec["Sim_Hour"])
        if self._last_sim_hour >= 0.0 and sim_hour < self._last_sim_hour:
            if self._current_day_pv_max > 5.0:
                self._recent_day_pv_peak = self._current_day_pv_max
            self._current_day_pv_max = 0.0
        self._last_sim_hour = sim_hour
        self._current_day_pv_max = max(self._current_day_pv_max, float(rec["P_PV_kW"]))

        X_row, temp_delta_1 = self._compute_single_feature_row(rec, dt_sec=dt_sec)

        if not self.is_loaded:
            return {
                "ai_ready": False,
                "pred_load_30m_kw": float(rec["P_Load_kW"]),
                "pred_pv_30m_kw": float(rec["P_PV_kW"]),
                "fault_prob_pct": 0.0,
                "pred_fault_class": 0,
                "pred_fault_label": "AI chưa nạp model",
                "ai_action": "DISABLED",
                "derate_factor": 1.0,
                "preventive_shutdown": False,
                "recommended_tou_soc": 75.0,
                "advisory_msg": "Chạy train_ai_models.py để kích hoạt AI",
            }

        # 1. Dự báo P_Load và P_PV trước 30 phút
        pred_load_30m = float(max(0.0, self.load_model.predict(X_row)[0]))
        future_hour = (sim_hour + 0.5) % 24.0
        if 6.0 <= future_hour <= 18.0:
            pred_pv_30m = float(max(0.0, self.pv_model.predict(X_row)[0]))
        else:
            pred_pv_30m = 0.0

        # 2. Cảnh báo sớm sự cố (Early Warning) & phân loại lớp lỗi
        ew_probs = self.ew_model.predict_proba(X_row)[0]
        fault_prob_pct = float(ew_probs[1] * 100.0) if len(ew_probs) > 1 else 0.0
        pred_class = int(self.type_model.predict(X_row)[0])

        # 3. Tối ưu mục tiêu sạc TOU ban đêm dựa trên chế độ thời tiết (nắng vs mưa dầm)
        if self._recent_day_pv_peak < 70.0:
            rec_tou_soc = 85.0  # Ngày mưa dầm / u ám -> tăng tích trữ điện giá rẻ
        elif self._recent_day_pv_peak > 165.0:
            rec_tou_soc = 55.0  # Ngày nắng đẹp -> chừa dung lượng hứng PV miễn phí buổi trưa
        else:
            rec_tou_soc = 70.0

        # 4. Cơ chế phản ứng 3 cấp độ có Khóa xác nhận vật lý (Physics-Informed Safety Guard)
        temp_c = float(rec["Temp_C"])
        v_dc = float(rec["V_DC"])
        physical_danger_confirmed = (
            (temp_c >= 48.0 and temp_delta_1 >= 0.8)
            or (v_dc <= 615.0)
            or (v_dc >= 835.0)
        )

        preventive_shutdown = False
        derate_factor = 1.0
        if fault_prob_pct >= 90.0 and physical_danger_confirmed:
            ai_action = "PREVENTIVE_SHUTDOWN"
            derate_factor = 0.0
            preventive_shutdown = True
            advisory_msg = (
                f"🛑 AI NGẮT PHÒNG NGỪA SỚM ({fault_prob_pct:.0f}% + Xác nhận vật lý: "
                f"T={temp_c:.1f}°C, V_DC={v_dc:.0f}V) -> Chặn nguy cơ cháy nổ/hư hại!"
            )
        elif fault_prob_pct >= 70.0:
            ai_action = "PRE_DERATING"
            derate_factor = 0.65 if fault_prob_pct < 90.0 else 0.50
            advisory_msg = (
                f"🟠 AI GIẢM TẢI PHÒNG NGỪA ({fault_prob_pct:.0f}% - {FAULT_CLASS_LABELS.get(pred_class, 'Bất thường')}): "
                f"Chủ động hạ công suất còn {int(derate_factor * 100)}%"
            )
        elif fault_prob_pct >= 40.0:
            ai_action = "ADVISORY"
            advisory_msg = (
                f"🟡 AI CẢNH BÁO SỚM ({fault_prob_pct:.0f}% - {FAULT_CLASS_LABELS.get(pred_class, 'Bất thường')}): "
                f"Đề nghị kỹ sư theo dõi nhiệt độ & điện áp DC"
            )
        else:
            ai_action = "NORMAL"
            advisory_msg = (
                f"🟢 AI Ổn định (Rủi ro: {fault_prob_pct:.1f}%) | "
                f"Dự báo 30p tới: Load {pred_load_30m:.0f} kW, PV {pred_pv_30m:.0f} kW | TOU đề xuất: {rec_tou_soc:.0f}%"
            )

        return {
            "ai_ready": True,
            "pred_load_30m_kw": round(pred_load_30m, 2),
            "pred_pv_30m_kw": round(pred_pv_30m, 2),
            "fault_prob_pct": round(fault_prob_pct, 1),
            "pred_fault_class": pred_class,
            "pred_fault_label": FAULT_CLASS_LABELS.get(pred_class, "Không xác định"),
            "ai_action": ai_action,
            "derate_factor": derate_factor,
            "preventive_shutdown": preventive_shutdown,
            "recommended_tou_soc": rec_tou_soc,
            "advisory_msg": advisory_msg,
        }
