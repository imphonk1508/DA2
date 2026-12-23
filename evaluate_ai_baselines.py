"""
Đánh giá đối chiếu các mô hình AI hiện tại với các Baseline cơ sở trên chính tập Test 6 ngày cuối (4.317 mẫu):
  1. Dự báo +30 phút: Persistence Baseline vs HistGradientBoostingRegressor vs HGB + Kẹp biên vật lý ban đêm (PV = 0 khi giờ < 5:30 hoặc > 18:30).
  2. Cảnh báo sớm 16 phút: Luật ngưỡng tĩnh (Temp >= 45°C | V_DC <= 615 V | V_DC >= 835 V) vs RandomForestClassifier.
"""

import numpy as np
import pandas as pd
import joblib
from sklearn.metrics import (
    mean_absolute_error,
    root_mean_squared_error,
    r2_score,
    confusion_matrix,
    precision_score,
    recall_score,
    f1_score,
)

from bess_ai_engine import (
    FAULT_EW_MODEL_PATH,
    FORECAST_MODEL_PATH,
    build_features_dataframe,
)


def evaluate_baselines(dataset_csv: str = "bess_ai_dataset.csv"):
    df = pd.read_csv(dataset_csv)
    df["Timestamp"] = pd.to_datetime(df["Timestamp"])

    X_all = build_features_dataframe(df)

    # Nhãn Cảnh báo sớm 16 phút (8 bước) — giống hệt train_ai_models.py
    ew_horizon_steps = 8
    is_alarm = (df["Alarm_Code"] > 0).astype(int)
    y_ew = pd.concat(
        [is_alarm.shift(-k).fillna(0) for k in range(ew_horizon_steps + 1)],
        axis=1,
    ).max(axis=1).astype(int)

    # Nhãn Dự báo +30 phút (15 bước) — giống hệt train_ai_models.py
    horizon = 15
    y_load_future = df["P_Load_kW"].shift(-horizon)
    y_pv_future = df["P_PV_kW"].shift(-horizon)

    valid_len = len(df) - horizon
    X = X_all.iloc[:valid_len].reset_index(drop=True)
    df_valid = df.iloc[:valid_len].reset_index(drop=True)
    y_ew = y_ew.iloc[:valid_len].reset_index(drop=True)
    y_load_future = y_load_future.iloc[:valid_len].reset_index(drop=True)
    y_pv_future = y_pv_future.iloc[:valid_len].reset_index(drop=True)

    # Chia tập theo thời gian 80% / 20% (24 ngày Train / 6 ngày Test = 4.317 mẫu)
    split_idx = int(len(X) * 0.80)
    X_test = X.iloc[split_idx:].reset_index(drop=True)
    df_test = df_valid.iloc[split_idx:].reset_index(drop=True)
    y_ew_test = y_ew.iloc[split_idx:].reset_index(drop=True)
    y_load_test = y_load_future.iloc[split_idx:].reset_index(drop=True)
    y_pv_test = y_pv_future.iloc[split_idx:].reset_index(drop=True)

    print(f"Tap Test 6 ngay cuoi: {len(X_test)} mau (support duong su co = {int(y_ew_test.sum())})\n")

    # Nạp mô hình đã huấn luyện
    ew_model = joblib.load(FAULT_EW_MODEL_PATH)
    fc_bundle = joblib.load(FORECAST_MODEL_PATH)
    load_model = fc_bundle["load_model"]
    pv_model = fc_bundle["pv_model"]

    # ==========================================================================
    # 1. BASELINE DỰ BÁO +30 PHÚT (PERSISTENCE vs HGB vs HGB + KẸP BIÊN BAN ĐÊM)
    # ==========================================================================
    pv_pers = df_test["P_PV_kW"].values
    load_pers = df_test["P_Load_kW"].values

    pv_hgb = np.clip(pv_model.predict(X_test), 0.0, None)
    load_hgb = np.clip(load_model.predict(X_test), 0.0, None)

    # Hậu xử lý kẹp biên vật lý cho PV tại thời điểm đích t + 30 phút
    target_ts = df_test["Timestamp"] + pd.Timedelta(minutes=30)
    target_hour = target_ts.dt.hour + target_ts.dt.minute / 60.0
    is_night = (target_hour < 5.5) | (target_hour > 18.5)
    pv_hgb_clamped = np.where(is_night, 0.0, pv_hgb)
    night_nonzero_before = int(((pv_hgb > 0.1) & is_night).sum())
    night_max_before = float(pv_hgb[is_night].max()) if is_night.any() else 0.0

    def reg_metrics(y_true, y_pred):
        return (
            float(mean_absolute_error(y_true, y_pred)),
            float(root_mean_squared_error(y_true, y_pred)),
            float(r2_score(y_true, y_pred)),
        )

    m_pv_pers = reg_metrics(y_pv_test, pv_pers)
    m_pv_hgb = reg_metrics(y_pv_test, pv_hgb)
    m_pv_clamp = reg_metrics(y_pv_test, pv_hgb_clamped)

    m_ld_pers = reg_metrics(y_load_test, load_pers)
    m_ld_hgb = reg_metrics(y_load_test, load_hgb)

    print("### Bang 1: So sanh Du bao +30 phut (Tap Test 4.317 mau)")
    print("| Muc tieu | Mo hinh | MAE (kW) | RMSE (kW) | R2 |")
    print("| :--- | :--- | :---: | :---: | :---: |")
    print(f"| Solar PV (+30p) | Persistence Baseline (P_t) | {m_pv_pers[0]:.2f} | {m_pv_pers[1]:.2f} | {m_pv_pers[2]:.4f} |")
    print(f"| Solar PV (+30p) | HistGradientBoosting (goc) | {m_pv_hgb[0]:.2f} | {m_pv_hgb[1]:.2f} | {m_pv_hgb[2]:.4f} |")
    print(f"| Solar PV (+30p) | HGB + Kep bien ban dem (0 kW) | {m_pv_clamp[0]:.2f} | {m_pv_clamp[1]:.2f} | {m_pv_clamp[2]:.4f} |")
    print(f"| Phu tai (+30p) | Persistence Baseline (P_t) | {m_ld_pers[0]:.2f} | {m_ld_pers[1]:.2f} | {m_ld_pers[2]:.4f} |")
    print(f"| Phu tai (+30p) | HistGradientBoosting | {m_ld_hgb[0]:.2f} | {m_ld_hgb[1]:.2f} | {m_ld_hgb[2]:.4f} |")
    print(f"\n[PV Night Clamp] So mau nhieu >0.1 kW ban dem bi triet tieu: {night_nonzero_before} (max truoc kep: {night_max_before:.2f} kW)\n")

    # ==========================================================================
    # 2. BASELINE CẢNH BÁO SỚM 16 PHÚT (LUẬT NGƯỠNG TĨNH vs RANDOM FOREST)
    # ==========================================================================
    static_pred = (
        (df_test["Temp_C"] >= 45.0)
        | (df_test["V_DC"] <= 615.0)
        | (df_test["V_DC"] >= 835.0)
    ).astype(int).values

    ew_prob = ew_model.predict_proba(X_test)[:, 1]
    rf_pred = (ew_prob >= 0.50).astype(int)

    def cls_metrics(y_true, y_pred):
        tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
        rec = recall_score(y_true, y_pred, zero_division=0) * 100.0
        prec = precision_score(y_true, y_pred, zero_division=0) * 100.0
        f1 = f1_score(y_true, y_pred, zero_division=0)
        far = (fp / (fp + tn)) * 100.0 if (fp + tn) > 0 else 0.0
        return rec, prec, f1, far, int(tp), int(fp), int(fn), int(tn)

    c_stat = cls_metrics(y_ew_test, static_pred)
    c_rf = cls_metrics(y_ew_test, rf_pred)

    print("### Bang 2: So sanh Canh bao som 16 phut (Tap Test 4.317 mau, 22 mau duong)")
    print("| Mo hinh | Recall (%) | Precision (%) | F1-Score | FAR (%) | TP / FP / FN |")
    print("| :--- | :---: | :---: | :---: | :---: | :---: |")
    print(f"| Luat nguong tinh (T>=45C / V_DC bien) | {c_stat[0]:.2f}% | {c_stat[1]:.2f}% | {c_stat[2]:.4f} | {c_stat[3]:.2f}% | {c_stat[4]} / {c_stat[5]} / {c_stat[6]} |")
    print(f"| RandomForestClassifier (19 dac trung) | {c_rf[0]:.2f}% | {c_rf[1]:.2f}% | {c_rf[2]:.4f} | {c_rf[3]:.2f}% | {c_rf[4]} / {c_rf[5]} / {c_rf[6]} |")


if __name__ == "__main__":
    evaluate_baselines()
