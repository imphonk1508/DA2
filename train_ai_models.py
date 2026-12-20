"""
Script huấn luyện và đánh giá các mô hình AI cho hệ thống BESS Digital Twin:
  1. Mô hình Cảnh báo sớm sự cố (Early Warning trước 16 phút) - RandomForestClassifier
  2. Mô hình Phân loại loại sự cố (Alarm Code 0-4)            - RandomForestClassifier
  3. Mô hình Dự báo ngắn hạn P_Load & P_PV trước 30 phút      - HistGradientBoostingRegressor

Chia tập theo đúng trình tự thời gian (24 ngày đầu Train / 6 ngày cuối Test - KHÔNG shuffle)
để chống rò rỉ dữ liệu chuỗi thời gian (Time-Series Data Leakage).
Xuất 2 bộ đồ thị chuẩn báo cáo Chương 3 & 4:
  - plot_ai_1_fault_evaluation.png   (Confusion Matrix, ROC Curve, Top Feature Importance)
  - plot_ai_2_forecast_30min.png     (Dự báo P_Load & P_PV 30 phút vs Thực tế trên tập Test)
"""

import os
import json
import numpy as np
import pandas as pd
import joblib
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingRegressor
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    roc_auc_score,
    roc_curve,
    f1_score,
    mean_absolute_error,
    root_mean_squared_error,
    r2_score,
)

from bess_ai_engine import (
    MODELS_DIR,
    AI_FEATURE_COLS,
    FAULT_EW_MODEL_PATH,
    FAULT_TYPE_MODEL_PATH,
    FORECAST_MODEL_PATH,
    build_features_dataframe,
)


def train_and_evaluate(dataset_csv: str = "bess_ai_dataset.csv"):
    os.makedirs(MODELS_DIR, exist_ok=True)

    df = pd.read_csv(dataset_csv)
    df["Timestamp"] = pd.to_datetime(df["Timestamp"])

    X_all = build_features_dataframe(df)

    # Nhãn 1: Cảnh báo sớm sự cố (Early Warning trong cửa sổ 8 bước tới = 16 phút, đạt chuẩn >= 15 phút)
    ew_horizon_steps = 8
    is_alarm = (df["Alarm_Code"] > 0).astype(int)
    y_ew = pd.concat(
        [is_alarm.shift(-k).fillna(0) for k in range(ew_horizon_steps + 1)],
        axis=1,
    ).max(axis=1).astype(int)

    # Nhãn 2: Phân loại trực tiếp 5 lớp Alarm_Code (0..4)
    y_type = df["Alarm_Code"].astype(int)

    # Nhãn 3: Dự báo ngắn hạn P_Load và P_PV sau 15 bước (30 phút)
    horizon = 15
    y_load_future = df["P_Load_kW"].shift(-horizon)
    y_pv_future = df["P_PV_kW"].shift(-horizon)

    valid_len = len(df) - horizon
    X = X_all.iloc[:valid_len].reset_index(drop=True)
    y_ew = y_ew.iloc[:valid_len].reset_index(drop=True)
    y_type = y_type.iloc[:valid_len].reset_index(drop=True)
    y_load_future = y_load_future.iloc[:valid_len].reset_index(drop=True)
    y_pv_future = y_pv_future.iloc[:valid_len].reset_index(drop=True)
    ts_valid = df["Timestamp"].iloc[:valid_len].reset_index(drop=True)

    # Chia tập theo thời gian: 80% đầu (24 ngày) Train | 20% cuối (6 ngày) Test
    split_idx = int(len(X) * 0.80)
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_ew_train, y_ew_test = y_ew.iloc[:split_idx], y_ew.iloc[split_idx:]
    y_type_train, y_type_test = y_type.iloc[:split_idx], y_type.iloc[split_idx:]
    y_load_train, y_load_test = y_load_future.iloc[:split_idx], y_load_future.iloc[split_idx:]
    y_pv_train, y_pv_test = y_pv_future.iloc[:split_idx], y_pv_future.iloc[split_idx:]
    ts_test = ts_valid.iloc[split_idx:]

    print("=== 1. HUẤN LUYỆN MÔ HÌNH CẢNH BÁO SỚM SỰ CỐ (EARLY WARNING 16 PHÚT) ===")
    ew_model = RandomForestClassifier(
        n_estimators=160,
        max_depth=12,
        min_samples_leaf=3,
        class_weight="balanced_subsample",
        random_state=42,
        n_jobs=-1,
    )
    ew_model.fit(X_train, y_ew_train)
    ew_prob = ew_model.predict_proba(X_test)[:, 1]
    ew_pred = (ew_prob >= 0.50).astype(int)
    ew_auc = float(roc_auc_score(y_ew_test, ew_prob))
    ew_f1 = float(f1_score(y_ew_test, ew_pred))
    print(f"ROC-AUC: {ew_auc:.4f} | F1-Score (Fault Early Warning): {ew_f1:.4f}")
    print(classification_report(y_ew_test, ew_pred, target_names=["Normal", "Fault_EW"], digits=4))

    print("=== 2. HUẤN LUYỆN MÔ HÌNH PHÂN LOẠI SỰ CỐ (ALARM CODE 0-4) ===")
    type_model = RandomForestClassifier(
        n_estimators=160,
        max_depth=14,
        min_samples_leaf=2,
        class_weight="balanced_subsample",
        random_state=42,
        n_jobs=-1,
    )
    type_model.fit(X_train, y_type_train)
    type_pred = type_model.predict(X_test)
    type_f1_macro = float(f1_score(y_type_test, type_pred, average="macro", zero_division=0))
    print(f"Macro F1-Score (Alarm Code 0-4): {type_f1_macro:.4f}")

    print("=== 3. HUẤN LUYỆN MÔ HÌNH DỰ BÁO NGẮN HẠN 30 PHÚT (P_LOAD & P_PV) ===")
    load_model = HistGradientBoostingRegressor(
        max_iter=180,
        max_depth=8,
        learning_rate=0.05,
        l2_regularization=1.0,
        random_state=42,
    )
    pv_model = HistGradientBoostingRegressor(
        max_iter=180,
        max_depth=8,
        learning_rate=0.05,
        l2_regularization=1.0,
        random_state=42,
    )
    load_model.fit(X_train, y_load_train)
    pv_model.fit(X_train, y_pv_train)

    load_pred = np.clip(load_model.predict(X_test), 0.0, None)
    pv_pred = np.clip(pv_model.predict(X_test), 0.0, None)

    load_mae = float(mean_absolute_error(y_load_test, load_pred))
    load_rmse = float(root_mean_squared_error(y_load_test, load_pred))
    load_r2 = float(r2_score(y_load_test, load_pred))

    pv_mae = float(mean_absolute_error(y_pv_test, pv_pred))
    pv_rmse = float(root_mean_squared_error(y_pv_test, pv_pred))
    pv_r2 = float(r2_score(y_pv_test, pv_pred))

    print(f"P_Load (30p) -> MAE: {load_mae:.2f} kW | RMSE: {load_rmse:.2f} kW | R2: {load_r2:.4f}")
    print(f"P_PV   (30p) -> MAE: {pv_mae:.2f} kW | RMSE: {pv_rmse:.2f} kW | R2: {pv_r2:.4f}")

    # Lưu các mô hình và báo cáo chỉ số
    joblib.dump(ew_model, FAULT_EW_MODEL_PATH)
    joblib.dump(type_model, FAULT_TYPE_MODEL_PATH)
    joblib.dump({"load_model": load_model, "pv_model": pv_model}, FORECAST_MODEL_PATH)

    metrics = {
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "early_warning_horizon_min": 16,
        "early_warning_roc_auc": round(ew_auc, 4),
        "early_warning_f1": round(ew_f1, 4),
        "fault_type_macro_f1": round(type_f1_macro, 4),
        "load_30m_mae_kw": round(load_mae, 2),
        "load_30m_rmse_kw": round(load_rmse, 2),
        "load_30m_r2": round(load_r2, 4),
        "pv_30m_mae_kw": round(pv_mae, 2),
        "pv_30m_rmse_kw": round(pv_rmse, 2),
        "pv_30m_r2": round(pv_r2, 4),
    }
    with open(os.path.join(MODELS_DIR, "ai_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2, ensure_ascii=False)

    # --- ĐỒ THỊ 1: Đánh giá Mô hình Cảnh báo sớm sự cố (Confusion Matrix + ROC + Feature Importance) ---
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.8))

    cm = confusion_matrix(y_ew_test, ew_pred)
    im = axes[0].imshow(cm, cmap="Blues")
    axes[0].set_xticks([0, 1])
    axes[0].set_yticks([0, 1])
    axes[0].set_xticklabels(["Bình thường", "Sự cố (EW)"])
    axes[0].set_yticklabels(["Bình thường", "Sự cố (EW)"])
    axes[0].set_xlabel("Dự đoán AI")
    axes[0].set_ylabel("Thực tế")
    axes[0].set_title(f"Confusion Matrix (F1 = {ew_f1:.3f})")
    for r in range(2):
        for c in range(2):
            txt_clr = "white" if cm[r, c] > cm.max() / 2 else "black"
            axes[0].text(c, r, f"{cm[r, c]:,}", ha="center", va="center", color=txt_clr, fontsize=11, fontweight="bold")
    fig.colorbar(im, ax=axes[0], fraction=0.046, pad=0.04)

    fpr, tpr, _ = roc_curve(y_ew_test, ew_prob)
    axes[1].plot(fpr, tpr, color="#2563EB", lw=2.2, label=f"ROC Curve (AUC = {ew_auc:.4f})")
    axes[1].plot([0, 1], [0, 1], color="gray", linestyle="--", lw=1.0)
    axes[1].set_xlabel("False Positive Rate")
    axes[1].set_ylabel("True Positive Rate")
    axes[1].set_title("Đường cong ROC - Cảnh báo sớm 16 phút")
    axes[1].legend(loc="lower right")
    axes[1].grid(True, alpha=0.3)

    importances = pd.Series(ew_model.feature_importances_, index=AI_FEATURE_COLS).sort_values().tail(10)
    axes[2].barh(importances.index, importances.values, color="#10B981")
    axes[2].set_xlabel("Mức độ quan trọng (Gini Importance)")
    axes[2].set_title("Top 10 Đặc trưng quan trọng nhất")
    axes[2].grid(True, axis="x", alpha=0.3)

    fig.suptitle("ĐÁNH GIÁ MÔ HÌNH AI CẢNH BÁO SỚM SỰ CỐ BESS (TẬP TEST 6 NGÀY CUỐI)", fontsize=12.5, fontweight="bold")
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    plt.savefig("plot_ai_1_fault_evaluation.png", dpi=260)
    plt.close(fig)

    # --- ĐỒ THỊ 2: Dự báo P_Load & P_PV 30 phút vs Thực tế (2 ngày mẫu trên tập Test) ---
    n_plot = min(1440, len(ts_test))  # 2 ngày = 1440 bước? 720 bước/ngày -> 1440 bước = 2 ngày
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 7.5), sharex=True)

    ax1.plot(ts_test.iloc[:n_plot], y_load_test.iloc[:n_plot], label="Phụ tải Thực tế (kW)", color="#EF4444", lw=1.6)
    ax1.plot(ts_test.iloc[:n_plot], load_pred[:n_plot], label=f"AI Dự báo 30p (MAE={load_mae:.1f} kW, R²={load_r2:.3f})", color="#1D4ED8", lw=1.4, linestyle="--")
    ax1.set_ylabel("Công suất [kW]")
    ax1.set_title("1. Dự báo Phụ tải (P_Load) trước 30 phút trên tập Kiểm thử (Test Set)")
    ax1.legend(loc="upper right")
    ax1.grid(True, alpha=0.3)

    ax2.plot(ts_test.iloc[:n_plot], y_pv_test.iloc[:n_plot], label="Solar PV Thực tế (kW)", color="#F59E0B", lw=1.6)
    ax2.plot(ts_test.iloc[:n_plot], pv_pred[:n_plot], label=f"AI Dự báo 30p (MAE={pv_mae:.1f} kW, R²={pv_r2:.3f})", color="#059669", lw=1.4, linestyle="--")
    ax2.set_ylabel("Công suất [kW]")
    ax2.set_xlabel("Thời gian (Tập Test - 2 ngày mẫu)")
    ax2.set_title("2. Dự báo Công suất Solar PV trước 30 phút trên tập Kiểm thử (Test Set)")
    ax2.legend(loc="upper right")
    ax2.grid(True, alpha=0.3)

    fig.suptitle("ĐÁNH GIÁ MÔ HÌNH AI DỰ BÁO PHỤ TẢI & ĐIỆN MẶT TRỜI NGẮN HẠN (30 PHÚT)", fontsize=12.5, fontweight="bold")
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig("plot_ai_2_forecast_30min.png", dpi=260)
    plt.close(fig)

    print("-> Đã lưu model vào thư mục models/ và xuất 2 đồ thị đánh giá AI:")
    print("   - plot_ai_1_fault_evaluation.png")
    print("   - plot_ai_2_forecast_30min.png")
    return metrics


if __name__ == "__main__":
    train_and_evaluate()
