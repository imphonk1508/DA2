"""
Script trực quan hóa (EDA & Time-Series Plots) cho bộ dữ liệu AI của hệ thống BESS.
Xuất 3 nhóm đồ thị chất lượng cao (300 DPI) phục vụ kiểm tra độ thực tế của dữ liệu và báo cáo AI:
  1. plot_1_timeseries_3days.png  : Phóng to 3 ngày vận hành chi tiết (PV, Load, BESS, Grid, SOC, V_DC, Temp).
  2. plot_2_overview_30days.png   : Toàn cảnh 30 ngày (biến thiên thời tiết từng ngày, suy hao SOH, điểm sự cố).
  3. plot_3_eda_distributions.png : Phân bố đặc trưng (Histograms) và Ma trận tương quan (Correlation Heatmap).
"""

import argparse
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates


def plot_3days_detail(df: pd.DataFrame, start_day: int = 0, n_days: int = 3, out_path: str = "plot_1_timeseries_3days.png"):
    t0 = df["Timestamp"].min() + pd.Timedelta(days=start_day)
    t1 = t0 + pd.Timedelta(days=n_days)
    sub = df[(df["Timestamp"] >= t0) & (df["Timestamp"] < t1)]

    fig, axes = plt.subplots(3, 1, figsize=(14, 10), sharex=True)

    # Panel 1: Công suất
    ax = axes[0]
    ax.plot(sub["Timestamp"], sub["P_PV_kW"], label="Solar PV (kW)", color="#F59E0B", lw=1.4)
    ax.plot(sub["Timestamp"], sub["P_Load_kW"], label="Phụ tải Load (kW)", color="#EF4444", lw=1.3, alpha=0.9)
    ax.plot(sub["Timestamp"], sub["P_Grid_kW"], label="Lưới PCC (kW)", color="#10B981", lw=1.4, linestyle="--")
    ax.plot(sub["Timestamp"], sub["P_BESS_kW"], label="BESS P_AC (kW)", color="#3B82F6", lw=1.2)
    ax.axhline(120.0, color="gray", linestyle=":", lw=1.0, label="Ngưỡng cắt đỉnh (120 kW)")
    ax.axhline(0.0, color="black", lw=0.6)
    ax.set_ylabel("Công suất [kW]")
    ax.set_title(f"1. Diễn biến chi tiết {n_days} ngày vận hành (Chu kỳ 2 phút) - Công suất PV / Load / BESS / Grid")
    ax.legend(loc="upper right", ncol=5, fontsize=8.5)
    ax.grid(True, alpha=0.3)

    # Panel 2: SOC & V_DC
    ax = axes[1]
    ax2 = ax.twinx()
    l1 = ax.plot(sub["Timestamp"], sub["SOC"], label="SOC (%)", color="#16A34A", lw=1.8)
    l2 = ax2.plot(sub["Timestamp"], sub["V_DC"], label="V_DC (V)", color="#8B5CF6", lw=1.2, alpha=0.85)
    ax.axhline(90.0, color="#DC2626", linestyle="--", lw=0.8)
    ax.axhline(10.0, color="#DC2626", linestyle="--", lw=0.8)
    ax.set_ylabel("SOC [%]")
    ax.set_ylim(0, 100)
    ax2.set_ylabel("Điện áp DC [V]", color="#6D28D9")
    ax.set_title("2. Đáp ứng Trạng thái sạc (SOC) và Điện áp cực DC (V_DC)")
    lines = l1 + l2
    ax.legend(lines, [l.get_label() for l in lines], loc="upper right", fontsize=9)
    ax.grid(True, alpha=0.3)

    # Panel 3: Nhiệt độ Pin, Môi trường & Dòng DC
    ax = axes[2]
    ax2 = ax.twinx()
    l1 = ax.plot(sub["Timestamp"], sub["Temp_C"], label="Nhiệt độ Pin (°C)", color="#F97316", lw=1.6)
    if "Ambient_Temp_C" in sub.columns:
        l2 = ax.plot(sub["Timestamp"], sub["Ambient_Temp_C"], label="Nhiệt độ môi trường (°C)", color="#64748B", lw=1.2, linestyle="--")
    else:
        l2 = []
    l3 = ax2.plot(sub["Timestamp"], sub["I_DC"].abs(), label="|I_DC| (A)", color="#EC4899", lw=1.0, alpha=0.65)
    ax.axhline(45.0, color="#DC2626", linestyle=":", lw=0.9, label="Ngưỡng Derating (45°C)")
    ax.set_ylabel("Nhiệt độ [°C]")
    ax2.set_ylabel("Biên độ dòng |I_DC| [A]", color="#BE185D")
    ax.set_xlabel("Thời gian")
    ax.set_title("3. Tương quan Dòng điện |I_DC|, Nhiệt độ Pin và Nhiệt độ Môi trường")
    lines = l1 + l2 + l3
    ax.legend(lines, [l.get_label() for l in lines], loc="upper right", ncol=3, fontsize=8.5)
    ax.grid(True, alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m %H:%M"))

    plt.tight_layout()
    plt.savefig(out_path, dpi=220)
    plt.close(fig)


def plot_30days_overview(df: pd.DataFrame, out_path: str = "plot_2_overview_30days.png"):
    df_day = df.set_index("Timestamp").resample("D").agg({
        "P_PV_kW": ["max", "mean"],
        "P_Load_kW": ["max", "mean"],
        "Temp_C": "max",
        "SOH": "last",
    })

    fig, axes = plt.subplots(3, 1, figsize=(14, 10), sharex=True)

    # Panel 1: Biến thiên PV & Phụ tải qua 30 ngày
    ax = axes[0]
    ax.plot(df_day.index, df_day[("P_PV_kW", "max")], marker="o", ms=4, label="PV Đỉnh ngày (kW)", color="#F59E0B", lw=1.8)
    ax.plot(df_day.index, df_day[("P_Load_kW", "mean")], marker="s", ms=3.5, label="Phụ tải TB ngày (kW)", color="#EF4444", lw=1.6)
    ax.plot(df_day.index, df_day[("P_Load_kW", "max")], linestyle="--", label="Phụ tải Đỉnh ngày (kW)", color="#991B1B", lw=1.2, alpha=0.8)
    ax.set_ylabel("Công suất [kW]")
    ax.set_title("1. Biến thiên Thời tiết (Solar PV) và Phụ tải theo từng ngày (30 ngày)")
    ax.legend(loc="upper right", ncol=3, fontsize=9)
    ax.grid(True, alpha=0.3)

    # Panel 2: Nhiệt độ & Điểm sự cố (Fault Episodes)
    ax = axes[1]
    ax.plot(df["Timestamp"], df["Temp_C"], color="#F97316", lw=0.8, label="Nhiệt độ Pin (°C)")
    faults = df[df["Scenario"] != "NORMAL"]
    if not faults.empty:
        ax.scatter(faults["Timestamp"], faults["Temp_C"], color="#DC2626", s=12, zorder=5, label=f"Sự cố chèn ({len(faults)} mẫu)")
    ax.axhline(45.0, color="#DC2626", linestyle="--", lw=0.9, label="Derating (45°C)")
    ax.set_ylabel("Nhiệt độ [°C]")
    ax.set_title("2. Diễn biến Nhiệt độ Pin và Các đợt Sự cố (Anomaly Episodes) trong 30 ngày")
    ax.legend(loc="upper right", ncol=3, fontsize=9)
    ax.grid(True, alpha=0.3)

    # Panel 3: Suy hao SOH & Dải SOC
    ax = axes[2]
    ax2 = ax.twinx()
    l1 = ax.plot(df["Timestamp"], df["SOH"], color="#2563EB", lw=2.0, label="SOH (%)")
    l2 = ax2.plot(df["Timestamp"], df["SOC"], color="#16A34A", lw=0.5, alpha=0.45, label="SOC (%)")
    ax.set_ylabel("SOH [%]", color="#1D4ED8")
    ax2.set_ylabel("SOC [%]", color="#15803D")
    ax2.set_ylim(0, 100)
    ax.set_xlabel("Ngày mô phỏng")
    ax.set_title("3. Xu hướng suy hao Sức khỏe Pin (SOH) và Chu kỳ Sạc/Xả (SOC)")
    lines = l1 + l2
    ax.legend(lines, [l.get_label() for l in lines], loc="lower left", fontsize=9)
    ax.grid(True, alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))

    plt.tight_layout()
    plt.savefig(out_path, dpi=220)
    plt.close(fig)


def plot_eda_and_correlation(df: pd.DataFrame, out_path: str = "plot_3_eda_distributions.png"):
    features = ["P_PV_kW", "P_Load_kW", "P_BESS_kW", "SOC", "V_DC", "Temp_C"]
    fig = plt.figure(figsize=(15, 9))
    gs = fig.add_gridspec(2, 4, width_ratios=[1, 1, 1, 1.45])

    colors = ["#F59E0B", "#EF4444", "#3B82F6", "#16A34A", "#8B5CF6", "#F97316"]
    for i, col in enumerate(features):
        ax = fig.add_subplot(gs[i // 3, i % 3])
        ax.hist(df[col].dropna(), bins=40, color=colors[i], alpha=0.82, edgecolor="white", lw=0.4)
        ax.set_title(f"Phân bố {col}", fontsize=10)
        ax.grid(True, alpha=0.25)

    # Heatmap tương quan ở cột phải
    corr_cols = [c for c in ["P_PV_kW", "P_Load_kW", "P_Grid_kW", "P_BESS_kW", "SOC", "V_DC", "I_DC", "Temp_C", "Grid_V_pu"] if c in df.columns]
    corr = df[corr_cols].corr()

    ax_hm = fig.add_subplot(gs[:, 3])
    im = ax_hm.imshow(corr.values, cmap="coolwarm", vmin=-1.0, vmax=1.0, aspect="auto")
    ax_hm.set_xticks(range(len(corr_cols)))
    ax_hm.set_yticks(range(len(corr_cols)))
    ax_hm.set_xticklabels(corr_cols, rotation=45, ha="right", fontsize=8.5)
    ax_hm.set_yticklabels(corr_cols, fontsize=8.5)
    ax_hm.set_title("Ma trận Tương quan (Pearson)", fontsize=11)

    for r in range(len(corr_cols)):
        for c in range(len(corr_cols)):
            val = corr.values[r, c]
            txt_color = "white" if abs(val) > 0.55 else "black"
            ax_hm.text(c, r, f"{val:.2f}", ha="center", va="center", color=txt_color, fontsize=7.5)

    fig.colorbar(im, ax=ax_hm, fraction=0.046, pad=0.04)
    plt.suptitle("Phân tích Khám phá Dữ liệu (EDA) - BESS AI Dataset (Chu kỳ 2 phút)", fontsize=13, y=0.99)
    plt.tight_layout()
    plt.savefig(out_path, dpi=220)
    plt.close(fig)


def plot_1month_full_report(df: pd.DataFrame, out_path: str = "plot_1month_full.png"):
    """
    Đồ thị tổng hợp chi tiết 1 tháng (30 ngày) chuẩn báo cáo đồ án (300 DPI) gồm 4 biểu đồ:
      1. Công suất theo ngày: PV đỉnh, Phụ tải đỉnh/TB, Lưới PCC TB & ngưỡng cắt đỉnh 120 kW.
      2. Trạng thái sạc SOC (%) & Điện áp cực DC (V_DC) kèm giới hạn bảo vệ (600V / 850V).
      3. Nhiệt độ Pin (°C), ngưỡng Derating (45°C), Trip (55°C) và phân loại các đợt sự cố (Alarm Code 1-4).
      4. Suy hao SOH (%) & Sản lượng điện năng Sạc / Xả BESS hàng ngày (kWh/ngày).
    """
    df_idx = df.set_index("Timestamp")
    dt_hours = (df["Timestamp"].iloc[1] - df["Timestamp"].iloc[0]).total_seconds() / 3600.0

    df_day = df_idx.resample("D").agg({
        "P_PV_kW": "max",
        "P_Load_kW": ["max", "mean"],
        "P_Grid_kW": "mean",
        "SOH": "last",
    })
    e_chg_day = (-df_idx["P_BESS_kW"].clip(upper=0.0) * dt_hours).resample("D").sum()
    e_dis_day = (df_idx["P_BESS_kW"].clip(lower=0.0) * dt_hours).resample("D").sum()

    fig, axes = plt.subplots(4, 1, figsize=(15, 13.5), sharex=True)

    # Panel 1: Công suất PV, Phụ tải & Lưới PCC theo ngày
    ax = axes[0]
    ax.plot(df_day.index, df_day[("P_PV_kW", "max")], marker="o", ms=3.5, lw=1.7, color="#F59E0B", label="PV Đỉnh ngày (kW)")
    ax.plot(df_day.index, df_day[("P_Load_kW", "max")], linestyle="--", lw=1.2, color="#991B1B", alpha=0.8, label="Phụ tải Đỉnh ngày (kW)")
    ax.plot(df_day.index, df_day[("P_Load_kW", "mean")], marker="s", ms=3.0, lw=1.6, color="#EF4444", label="Phụ tải TB ngày (kW)")
    ax.plot(df_day.index, df_day[("P_Grid_kW", "mean")], marker="^", ms=3.2, lw=1.7, color="#10B981", label="Lưới PCC TB ngày (kW)")
    ax.axhline(120.0, color="#475569", linestyle=":", lw=1.1, label="Ngưỡng cắt đỉnh (120 kW)")
    ax.set_ylabel("Công suất [kW]")
    ax.set_title("1. Diễn biến Công suất Solar PV, Phụ tải và Lưới điện PCC trong 1 tháng (30 ngày)")
    ax.legend(loc="upper right", ncol=5, fontsize=8.5)
    ax.grid(True, alpha=0.3)

    # Panel 2: SOC & V_DC suốt 30 ngày
    ax = axes[1]
    ax2 = ax.twinx()
    l1 = ax.plot(df["Timestamp"], df["SOC"], color="#16A34A", lw=0.75, alpha=0.85, label="SOC (%)")
    l2 = ax2.plot(df["Timestamp"], df["V_DC"], color="#7C3AED", lw=0.75, alpha=0.75, label="V_DC (V)")
    ax.axhline(90.0, color="#15803D", linestyle="--", lw=0.8, alpha=0.7)
    ax.axhline(10.0, color="#15803D", linestyle="--", lw=0.8, alpha=0.7)
    l3 = [ax2.axhline(850.0, color="#DC2626", linestyle=":", lw=1.0, label="Giới hạn V_DC (600V / 850V)")]
    ax2.axhline(600.0, color="#DC2626", linestyle=":", lw=1.0)
    ax.set_ylabel("SOC [%]", color="#15803D")
    ax.set_ylim(0, 102)
    ax2.set_ylabel("Điện áp DC [V]", color="#6D28D9")
    ax2.set_ylim(490, 890)
    ax.set_title("2. Chu kỳ Trạng thái sạc (SOC) và Điện áp cực DC (V_DC) kèm ngưỡng bảo vệ")
    lines = l1 + l2 + l3
    ax.legend(lines, [l.get_label() for l in lines], loc="upper right", ncol=3, fontsize=8.5)
    ax.grid(True, alpha=0.3)

    # Panel 3: Nhiệt độ Pin & Phân loại Alarm Code 1-4
    ax = axes[2]
    ax.plot(df["Timestamp"], df["Temp_C"], color="#F97316", lw=0.9, label="Nhiệt độ Pin (°C)")
    ax.axhline(45.0, color="#D97706", linestyle="--", lw=1.0, label="Derating (45°C)")
    ax.axhline(55.0, color="#DC2626", linestyle="-.", lw=1.1, label="Emergency Trip (55°C)")
    alarm_styles = {
        1: ("#2563EB", "Code 1: Low SOC / UV"),
        2: ("#9333EA", "Code 2: High SOC / OV"),
        3: ("#EAB308", "Code 3: High Temp"),
        4: ("#DC2626", "Code 4: Latched Trip"),
    }
    for code, (clr, lbl) in alarm_styles.items():
        sub_a = df[df["Alarm_Code"] == code]
        if not sub_a.empty:
            ax.scatter(sub_a["Timestamp"], sub_a["Temp_C"], color=clr, s=16, zorder=5, label=f"{lbl} ({len(sub_a)})")
    ax.set_ylabel("Nhiệt độ [°C]")
    ax.set_title("3. Diễn biến Nhiệt độ Pin và Phân loại các Cảnh báo / Sự cố (Alarm Code 1-4)")
    ax.legend(loc="upper right", ncol=4, fontsize=8.0)
    ax.grid(True, alpha=0.3)

    # Panel 4: Sản lượng Sạc/Xả mỗi ngày & Suy hao SOH
    ax = axes[3]
    ax2 = ax.twinx()
    bar_w = pd.Timedelta(hours=8)
    b1 = ax.bar(e_chg_day.index - pd.Timedelta(hours=4.5), e_chg_day.values, width=bar_w, color="#3B82F6", alpha=0.75, label="Điện năng Sạc ngày (kWh)")
    b2 = ax.bar(e_dis_day.index + pd.Timedelta(hours=4.5), e_dis_day.values, width=bar_w, color="#10B981", alpha=0.75, label="Điện năng Xả ngày (kWh)")
    l_soh = ax2.plot(df["Timestamp"], df["SOH"], color="#1E3A8A", lw=2.2, label="SOH (%)")
    ax.set_ylabel("Điện năng [kWh/ngày]")
    ax2.set_ylabel("SOH [%]", color="#1E3A8A")
    ax.set_xlabel("Thời gian mô phỏng (Tháng 06/2026)")
    ax.set_title("4. Sản lượng Điện năng Sạc/Xả BESS hàng ngày và Xu hướng Suy hao SOH")
    h1, lb1 = ax.get_legend_handles_labels()
    h2, lb2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, lb1 + lb2, loc="lower left", ncol=3, fontsize=8.5)
    ax.grid(True, alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))

    fig.suptitle("BÁO CÁO VẬN HÀNH HỆ THỐNG BESS TRONG 1 THÁNG (30 NGÀY - 21,600 MẪU, CHU KỲ 2 PHÚT)", fontsize=13.5, fontweight="bold", y=0.995)
    plt.tight_layout(rect=[0, 0, 1, 0.985])
    plt.savefig(out_path, dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Vẽ đồ thị phân tích bộ dữ liệu BESS AI")
    parser.add_argument("--input", type=str, default="bess_ai_dataset.csv", help="File CSV đầu vào")
    parser.add_argument("--start-day", type=int, default=0, help="Ngày bắt đầu cho đồ thị phóng to 3 ngày")
    args = parser.parse_args()

    df = pd.read_csv(args.input)
    df["Timestamp"] = pd.to_datetime(df["Timestamp"])

    plot_3days_detail(df, start_day=args.start_day, n_days=3)
    plot_30days_overview(df)
    plot_eda_and_correlation(df)
    plot_1month_full_report(df)
    print("Đã xuất 4 đồ thị thành công:")
    print(" - plot_1_timeseries_3days.png")
    print(" - plot_2_overview_30days.png")
    print(" - plot_3_eda_distributions.png")
    print(" - plot_1month_full.png")
