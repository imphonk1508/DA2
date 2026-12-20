import asyncio
import csv
import os
from collections import deque
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from asyncua import Client
from bess_model import SimulationConfig
from scada_auth import authenticate, is_admin, log_audit_event, read_audit_log

OPCUA_URL = SimulationConfig.OPCUA_ENDPOINT
CSV_FILENAME = SimulationConfig.CSV_FILENAME

st.set_page_config(page_title="SCADA BESS Control Center", layout="wide")

# Danh mục mô tả chi tiết cho từng Kịch bản QA
SCENARIO_DESCRIPTIONS = {
    "NORMAL": "✅ **Vận hành Chuẩn (Normal Operation):** Tự động sạc điện mặt trời dư buổi trưa, sạc lưới giờ thấp điểm (00:00–05:00) và xả cắt đỉnh giữ lưới PCC phẳng ở ngưỡng cài đặt.",
    "SCENARIO_1_DEEP_DISCHARGE": "🔋 **Kịch bản 1 (Deep Discharge - SOC = 5%):** SOC khởi tạo 5% (< 10%). Hệ thống lập tức bật **Interlock Xả**, ép P_cmd = 0 kW. Khóa chặt bằng dải trễ **Hysteresis 2%** (chỉ mở khóa khi SOC >= 12% và V_DC > 610V).",
    "SCENARIO_2_DC_UNDERVOLTAGE": "⚡ **Kịch bản 2 (Sụt áp DC do Nội trở - Voltage Sag):** SOC ở 15% (> 10%) nhưng xả dòng lớn ~350A làm sụt áp nội trở kéo **V_DC < 600V**. Bảo vệ lập tức khóa xả và kích hoạt **Fast Ramp-Down (giảm tải nhanh x5)** + Hold-off chống chattering.",
    "SCENARIO_3_THERMAL_RUNAWAY": "🔥 **Kịch bản 3 (Quá nhiệt / Thermal Runaway > 55°C):** Hỏng quạt HVAC kèm phát nhiệt nội bộ bất thường, nhiệt độ tăng từ 52.5°C vượt 55°C. Từ 45–55°C giảm tải tuyến tính; vượt 55°C kích hoạt **Latched Trip** cắt tức thời P=0, Q=0. Từ chối Reset Trip nếu nhiệt độ vẫn >= 50°C.",
    "SCENARIO_4_OVERLOAD_GRID_SAG": "🚨 **Kịch bản 4 (Quá tải 500kW + Lưới sụt áp 0.85 p.u):** EMS kẹp lệnh P ở đúng định mức **200 kW**. Bộ Volt-VAr đòi bù 225 kVAr nhưng EMS tự nhận thức giới hạn biểu kiến **S_max = 250 kVA (P-Priority)** nên kẹp Q chuẩn xác ở **150 kVAr**.",
    "SCENARIO_5_DC_OVERVOLTAGE": "☀️ **Kịch bản 5 (Quá áp DC khi Sạc mạnh - DC Overvoltage > 850V):** SOC ở 84.5% (< 90%), nội trở tăng cao khi trưa nắng gắt bơm dòng sạc -200 kW đẩy **V_DC vượt 850V**. Bật **Interlock Sạc** và giảm tải nhanh trước cả khi SOC chạm 90%.",
    "SCENARIO_6_CLOUD_TRANSIENT": "☁️ **Kịch bản 6 (Đám mây che đột ngột - Cloud Transient):** Đang sạc nắng trưa (-150 kW) thì mây che làm P_PV tụt về 15 kW (tải 300 kW), buộc đảo chiều sang xả +165 kW. Kiểm chứng bộ **Ramp-rate Limiter (60 kW/phút)** chuyển công suất mượt mà qua 3 bước."
}

SCADA_READ_TAGS = [
    "Sim_Time", "SOC", "SOH", "V_DC", "I_DC", "Temp",
    "P_AC_kW", "Q_AC_kVAr", "S_kVA", "PCS_Status",
    "P_PV_kW", "P_Load_kW", "P_Grid_kW", "Grid_V_pu",
    "Alarm_Message", "Alarm_Code", "Interlock_Charge", "Interlock_Discharge",
    "KPI_Energy_Charged_kWh", "KPI_Energy_Discharged_kWh", "KPI_RoundTrip_Eff",
    "Ctrl_Mode", "Ctrl_P_Setpoint_kW", "Ctrl_Q_Setpoint_kVAr",
    "Ctrl_Grid_Breaker", "Ctrl_Battery_Breaker",
    "Ctrl_Peak_Threshold_kW", "Ctrl_TOU_Target_SOC", "Ctrl_Sim_Dt_Sec", "Sim_Scenario",
    "AI_Pred_Load_kW", "AI_Pred_PV_kW", "AI_Fault_Prob_Pct", "AI_Action", "AI_Advisory_Msg",
]

SPEED_OPTIONS = {
    "🚀 120x (1s = 2 phút - Xem nhanh 24h)": 120.0,
    "⚡ 30x (1s = 30 giây - Quan sát vừa)": 30.0,
    "🐢 10x (1s = 10 giây - Demo AI Early Warning)": 10.0,
    "⏱️ 1x (Thời gian thực 1s = 1 giây)": 1.0,
}


def read_csv_tail_fast(filepath: str, n_rows: int = SimulationConfig.SCADA_TAIL_ROWS) -> pd.DataFrame:
    if not os.path.exists(filepath):
        return pd.DataFrame()
    with open(filepath, mode="r", encoding="utf-8", newline="") as f:
        header_line = f.readline()
        if not header_line:
            return pd.DataFrame()
        headers = next(csv.reader([header_line]))
        tail_lines = deque(f, maxlen=n_rows)

    rows = [row for row in csv.reader(tail_lines) if len(row) == len(headers)]
    if not rows:
        return pd.DataFrame(columns=headers)

    df = pd.DataFrame(rows, columns=headers)
    numeric_cols = [
        "Sim_Hour", "P_PV_kW", "P_Load_kW", "P_Grid_kW",
        "P_BESS_kW", "Q_BESS_kVAr", "SOC", "SOH", "V_DC", "I_DC", "Temp_C", "Alarm_Code"
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


async def communicate_opcua(write_cmds=None):
    """
    Giao tiếp OPC UA tối ưu: phân giải node song song và đọc theo lô (client.read_values)
    trong 1 gói tin mạng duy nhất thay vì đọc tuần tự từng tag.
    """
    async with Client(url=OPCUA_URL, timeout=3.0) as client:
        uri = SimulationConfig.OPCUA_NAMESPACE
        idx = await client.get_namespace_index(uri)
        bess = await client.nodes.objects.get_child([f"{idx}:BESS_Station"])

        if write_cmds:
            write_items = list(write_cmds.items())
            write_nodes = await asyncio.gather(
                *(bess.get_child([f"{idx}:{tag_name}"]) for tag_name, _ in write_items)
            )
            await asyncio.gather(
                *(node.write_value(val) for node, (_, val) in zip(write_nodes, write_items))
            )

        read_nodes = await asyncio.gather(
            *(bess.get_child([f"{idx}:{t}"]) for t in SCADA_READ_TAGS)
        )
        values = await client.read_values(read_nodes)
        return dict(zip(SCADA_READ_TAGS, values))


def send_admin_command(write_cmds: dict, action_name: str, details: str = ""):
    """
    Hàm bảo vệ lớp 2 (Backend RBAC Guard): Chỉ cho phép tài khoản ADMIN gửi lệnh ghi OPC UA
    và tự động ghi nhận vào nhật ký kiểm toán (scada_audit_log.csv).
    """
    user = st.session_state.get("auth_user")
    if not user or not is_admin(user.get("role")):
        raise PermissionError("Tài khoản hiện tại không có quyền điều khiển (chỉ dành cho Admin).")

    data = asyncio.run(communicate_opcua(write_cmds=write_cmds))
    log_audit_event(user["username"], user["role"], action_name, details)
    st.session_state["latest_opcua_data"] = data
    return data


def render_login_page():
    """Màn hình đăng nhập phân quyền SCADA BESS."""
    st.markdown("<br>", unsafe_allow_html=True)
    _, center_col, _ = st.columns([1.2, 1.6, 1.2])
    with center_col:
        st.title("🔐 ĐĂNG NHẬP HỆ THỐNG SCADA BESS")
        st.caption("Hệ thống Giám sát & Điều khiển Trạm Lưu trữ Năng lượng Pin (OPC UA / HMI)")

        with st.form("login_form"):
            username = st.text_input("Tên đăng nhập", placeholder="admin hoặc viewer")
            password = st.text_input("Mật khẩu", type="password", placeholder="Nhập mật khẩu...")
            login_btn = st.form_submit_button("🚪 Đăng nhập", use_container_width=True, type="primary")

        if login_btn:
            user = authenticate(username, password)
            if user:
                st.session_state["auth_user"] = user
                log_audit_event(user["username"], user["role"], "LOGIN", "Đăng nhập thành công")
                st.rerun()
            else:
                st.error("❌ Sai tên đăng nhập hoặc mật khẩu!")

        with st.expander("ℹ️ Tài khoản demo phân quyền (RBAC)"):
            st.markdown(
                "- **Quản trị / Vận hành (`admin`):** Tài khoản `admin` | Mật khẩu `admin123` — Toàn quyền đóng/cắt hòa lưới, đóng/cắt pin, chỉnh thông số, chạy kịch bản QA.\n"
                "- **Người dùng giám sát (`viewer`):** Tài khoản `viewer` | Mật khẩu `viewer123` — Chỉ xem thông số, đồ thị và tải dữ liệu CSV (Read-Only)."
            )


# --- KIỂM TRA PHIÊN ĐĂNG NHẬP ---
if "auth_user" not in st.session_state:
    st.session_state["auth_user"] = None
if "latest_opcua_data" not in st.session_state:
    st.session_state["latest_opcua_data"] = None

if st.session_state["auth_user"] is None:
    render_login_page()
    st.stop()

current_user = st.session_state["auth_user"]
user_is_admin = is_admin(current_user["role"])

# --- SIDEBAR: THÔNG TIN TÀI KHOẢN & BẢNG ĐIỀU KHIỂN PHÂN QUYỀN ---
st.sidebar.title("🎛️ BẢNG ĐIỀU KHIỂN SCADA")
if user_is_admin:
    st.sidebar.success(f"🛡️ **{current_user['display_name']}** (`{current_user['username']}`)")
else:
    st.sidebar.info(f"👤 **{current_user['display_name']}** (`{current_user['username']}`)")

if st.sidebar.button("🚪 Đăng xuất", use_container_width=True):
    log_audit_event(current_user["username"], current_user["role"], "LOGOUT", "Đăng xuất hệ thống")
    st.session_state["auth_user"] = None
    st.session_state["latest_opcua_data"] = None
    st.rerun()

st.sidebar.markdown("Giao thức: **OPC UA** (`Port 4840`)")
st.sidebar.markdown("---")

if user_is_admin:
    # 1. Công tắc Đóng/Cắt Hòa lưới & Tổ hợp Pin
    st.sidebar.subheader("🔌 1. Đóng/Cắt Hòa lưới & Pin")
    b_col1, b_col2 = st.sidebar.columns(2)
    with b_col1:
        if st.button("🟢 Đóng Hòa lưới", use_container_width=True):
            try:
                send_admin_command({"Ctrl_Grid_Breaker": True}, "GRID_BREAKER", "ĐÓNG hòa lưới (Grid-Tied)")
                st.sidebar.success("Đã ĐÓNG hòa lưới!")
            except Exception as e:
                st.sidebar.error(f"Lỗi: {e}")
        if st.button("🟢 Đóng Pin DC", use_container_width=True):
            try:
                send_admin_command({"Ctrl_Battery_Breaker": True}, "BATTERY_BREAKER", "ĐÓNG contactor Pin DC")
                st.sidebar.success("Đã ĐÓNG Pin DC!")
            except Exception as e:
                st.sidebar.error(f"Lỗi: {e}")
    with b_col2:
        if st.button("🔴 Cắt Hòa lưới", use_container_width=True):
            try:
                send_admin_command({"Ctrl_Grid_Breaker": False}, "GRID_BREAKER", "CẮT hòa lưới (Islanded)")
                st.sidebar.warning("Đã CẮT hòa lưới!")
            except Exception as e:
                st.sidebar.error(f"Lỗi: {e}")
        if st.button("🔴 Cắt Pin DC", use_container_width=True):
            try:
                send_admin_command({"Ctrl_Battery_Breaker": False}, "BATTERY_BREAKER", "CẮT cách ly Pin DC")
                st.sidebar.warning("Đã CẮT cách ly Pin DC!")
            except Exception as e:
                st.sidebar.error(f"Lỗi: {e}")

    st.sidebar.markdown("---")
    st.sidebar.subheader("⏱️ 1B. Tốc độ Mô phỏng (Demo AI)")
    speed_label = st.sidebar.selectbox(
        "Chọn tốc độ thời gian:",
        list(SPEED_OPTIONS.keys()),
        index=0,
        help="Chọn 10x hoặc 30x trước khi bấm Kịch bản 2/3/5 để nhìn rõ AI cảnh báo sớm 16 phút từng bước.",
    )
    if st.sidebar.button("⏱️ Áp dụng Tốc độ Mô phỏng", use_container_width=True):
        dt_val = SPEED_OPTIONS[speed_label]
        try:
            send_admin_command({"Ctrl_Sim_Dt_Sec": float(dt_val)}, "SIM_SPEED", f"Đổi tốc độ sang {speed_label} (dt={dt_val}s)")
            st.sidebar.success(f"Đã chuyển tốc độ: {int(dt_val)}x!")
        except Exception as e:
            st.sidebar.error(f"Lỗi đổi tốc độ: {e}")

    st.sidebar.markdown("---")

    # 2. Điều chỉnh thông số vận hành & P/Q Setpoint
    with st.sidebar.form("control_form"):
        st.subheader("⚙️ 2. Chế độ & Thông số Vận hành")
        mode_select = st.selectbox("Chế độ vận hành (EMS Mode):", ["AUTO", "AI-AUTO", "MANUAL"])
        peak_thresh_input = st.slider("Ngưỡng cắt đỉnh PCC (kW):", 50.0, 250.0, 120.0, step=10.0)
        tou_soc_input = st.slider("Mục tiêu sạc TOU ban đêm (%):", 30.0, 85.0, 75.0, step=5.0)
        p_set_input = st.slider("P Setpoint MANUAL (kW) [+: Xả | -: Sạc]:", -200.0, 200.0, 0.0, step=10.0)
        q_set_input = st.slider("Q Setpoint MANUAL (kVAr):", -150.0, 150.0, 0.0, step=10.0)
        submit_btn = st.form_submit_button("🚀 Áp dụng Thông số & Setpoint")

    if submit_btn:
        cmds = {
            "Ctrl_Mode": mode_select,
            "Ctrl_Peak_Threshold_kW": float(peak_thresh_input),
            "Ctrl_TOU_Target_SOC": float(tou_soc_input),
            "Ctrl_P_Setpoint_kW": float(p_set_input),
            "Ctrl_Q_Setpoint_kVAr": float(q_set_input),
        }
        try:
            send_admin_command(
                cmds,
                "UPDATE_PARAMS",
                f"Mode={mode_select}, Peak={peak_thresh_input}kW, TOU={tou_soc_input}%, P={p_set_input}kW, Q={q_set_input}kVAr",
            )
            st.sidebar.success("Đã ghi thông số xuống OPC UA Server!")
        except Exception as e:
            st.sidebar.error(f"Lỗi ghi lệnh OPC UA: {e}")

    st.sidebar.markdown("---")
    st.sidebar.subheader("🛠️ 3. Thao tác Khẩn cấp & Bảo trì")
    col_btn1, col_btn2 = st.sidebar.columns(2)
    with col_btn1:
        if st.button("🔄 Thử Reset Trip", use_container_width=True):
            try:
                send_admin_command({"Ctrl_Reset_Trip": True}, "RESET_TRIP", "Gửi lệnh giải trừ Trip/Lockout")
            except Exception as e:
                st.sidebar.error(f"Lỗi Reset Trip: {e}")
    with col_btn2:
        if st.button("❄️ Bật Làm mát HVAC", use_container_width=True):
            try:
                send_admin_command({"Ctrl_Repair_Cooling": True}, "REPAIR_HVAC", "Bật quạt HVAC dự phòng")
            except Exception as e:
                st.sidebar.error(f"Lỗi bật HVAC: {e}")
else:
    st.sidebar.warning(
        "🔒 **Chế độ Chỉ xem (Read-Only)**\n\n"
        "Tài khoản `viewer` chỉ được theo dõi thông số, xem đồ thị và tải dữ liệu CSV. "
        "Không thể đóng/cắt thiết bị hay thay đổi thông số."
    )

st.sidebar.markdown("---")
auto_refresh = st.sidebar.checkbox("Tự động làm mới (Real-time 1s)", value=True)

# --- MÀN HÌNH CHÍNH SCADA HMI ---
st.title("⚡ HỆ THỐNG GIÁM SÁT VÀ ĐIỀU KHIỂN TRẠM BESS (SCADA / HMI)")


def _render_scada_live_panel():
    try:
        prefetched = st.session_state.pop("latest_opcua_data", None)
        d = prefetched if prefetched is not None else asyncio.run(communicate_opcua())
        active_scen = d["Sim_Scenario"]

        # Thanh trạng thái máy cắt Hòa lưới & Tổ hợp Pin
        br1, br2, br3, br4 = st.columns(4)
        grid_on = bool(d.get("Ctrl_Grid_Breaker", True))
        batt_on = bool(d.get("Ctrl_Battery_Breaker", True))
        if grid_on:
            br1.success("🔌 **Hòa lưới PCC:** ĐANG ĐÓNG (Grid-Tied)")
        else:
            br1.error("🔌 **Hòa lưới PCC:** ĐÃ CẮT (Islanded)")

        if batt_on:
            br2.success("🔋 **Contactor Pin DC:** ĐANG ĐÓNG (Online)")
        else:
            br2.error("🔋 **Contactor Pin DC:** ĐÃ CẮT (Isolated)")

        br3.info(f"🎯 **Ngưỡng cắt đỉnh:** `{d.get('Ctrl_Peak_Threshold_kW', 120.0):.0f} kW` | TOU: `{d.get('Ctrl_TOU_Target_SOC', 75.0):.0f}%`")
        cur_dt = float(d.get("Ctrl_Sim_Dt_Sec", 120.0))
        br4.info(f"⏱️ **Tốc độ mô phỏng:** `{int(cur_dt)}x` (`1s = {int(cur_dt)}s`)")

        # Hiển thị hộp thuyết minh kịch bản đang chạy
        st.info(SCENARIO_DESCRIPTIONS.get(active_scen, "Đang chạy kịch bản tùy chỉnh."))

        # 1. Thanh trạng thái Cảnh báo
        if d["Alarm_Code"] == 0 and d["Alarm_Message"] == "NORMAL":
            st.success(
                f"🟢 **HỆ THỐNG BÌNH THƯỜNG** | Thời gian: `{d['Sim_Time']}` | "
                f"Chế độ: `{d['Ctrl_Mode']}` | Kịch bản: `{active_scen}` | Áp lưới PCC: `{d['Grid_V_pu']} p.u.`"
            )
        else:
            st.error(
                f"🚨 **BÁO ĐỘNG (ALARM CODE {d['Alarm_Code']}):** {d['Alarm_Message']} | "
                f"Thời gian: `{d['Sim_Time']}` | Áp lưới PCC: `{d['Grid_V_pu']} p.u.`"
            )

        # 2. Khối hiển thị thông số thời gian thực
        col1, col2, col3, col4, col5, col6 = st.columns(6)
        col1.metric("Trạng thái sạc (SOC)", f"{d['SOC']} %", f"SOH: {d['SOH']} %")
        col2.metric("Công suất BESS (P)", f"{d['P_AC_kW']} kW", d["PCS_Status"])
        col3.metric("Phản kháng BESS (Q)", f"{d['Q_AC_kVAr']} kVAr", f"S: {d['S_kVA']} / 250 kVA")
        col4.metric("Điện áp / Dòng DC", f"{d['V_DC']} V", f"I_DC: {d['I_DC']} A")
        col5.metric("Nhiệt độ Pin", f"{d['Temp']} °C", "Trip: 55°C | Derate: 45°C")
        col6.metric("Đồng hồ Lưới (Meter)", f"{d['P_Grid_kW']} kW", f"Load: {d['P_Load_kW']} | PV: {d['P_PV_kW']} kW")

        st.markdown("---")

        # 3. Khối hiển thị Interlock và Chỉ số KPI Năng lượng
        k1, k2, k3, k4, k5 = st.columns(5)
        k1.warning(f"🔒 **Interlock Sạc:** {'ĐANG KHÓA (ACTIVE)' if d['Interlock_Charge'] else 'Mở (Normal)'}")
        k2.warning(f"🔒 **Interlock Xả:** {'ĐANG KHÓA (ACTIVE)' if d['Interlock_Discharge'] else 'Mở (Normal)'}")
        k3.metric("⚡ Tổng điện năng Sạc", f"{d['KPI_Energy_Charged_kWh']} kWh")
        k4.metric("🔋 Tổng điện năng Xả", f"{d['KPI_Energy_Discharged_kWh']} kWh")
        k5.metric("📊 Hiệu suất chu kỳ (RTE KPI)", f"{d['KPI_RoundTrip_Eff']} %")

        # 3B. KHỐI AI GIÁM SÁT, DỰ BÁO 30 PHÚT & BẢO VỆ PHÒNG NGỪA (3-LAYER DEFENSE-IN-DEPTH)
        st.markdown("---")
        st.subheader("🤖 AI Giám sát, Dự báo 30 phút & Cảnh báo sớm (3-Layer Safety)")
        ai_action = d.get("AI_Action", "NORMAL")
        ai_msg = d.get("AI_Advisory_Msg", "Đang chờ dữ liệu AI...")
        ai_prob = float(d.get("AI_Fault_Prob_Pct", 0.0))
        ai_load = float(d.get("AI_Pred_Load_kW", 0.0))
        ai_pv = float(d.get("AI_Pred_PV_kW", 0.0))

        if ai_action == "PREVENTIVE_SHUTDOWN":
            st.error(ai_msg)
        elif ai_action in ("PRE_DERATING", "ADVISORY"):
            st.warning(ai_msg)
        else:
            st.success(ai_msg)

        a1, a2, a3, a4 = st.columns(4)
        a1.metric("🔮 Dự báo Phụ tải (+30p)", f"{ai_load:.1f} kW", f"Hiện tại: {d['P_Load_kW']} kW")
        a2.metric("☀️ Dự báo Solar PV (+30p)", f"{ai_pv:.1f} kW", f"Hiện tại: {d['P_PV_kW']} kW")
        a3.metric("⚠️ Xác suất Sự cố (16p tới)", f"{ai_prob:.1f} %", "Ngưỡng Derate: 70% | Cắt: 90%")
        a4.metric("🛡️ Cấp độ Tác động AI", ai_action, f"EMS Mode: {d['Ctrl_Mode']}")

        # 4. HỆ THỐNG 4 ĐỒ THỊ XU HƯỚNG ĐỘC LẬP
        st.subheader("📈 Đồ thị Xu hướng Vận hành (SCADA Real-time Trends)")
        df = read_csv_tail_fast(CSV_FILENAME, n_rows=SimulationConfig.SCADA_TAIL_ROWS)

        if not df.empty:
            chart_col1, chart_col2 = st.columns(2)

            with chart_col1:
                fig1 = go.Figure()
                fig1.add_trace(go.Scatter(x=df["Timestamp"], y=df["P_PV_kW"], name="Solar PV (kW)", line=dict(color="#FFD700", width=2.5)))
                fig1.add_trace(go.Scatter(x=df["Timestamp"], y=df["P_Load_kW"], name="Phụ tải (kW)", line=dict(color="#FF4B4B", width=2.5)))
                fig1.update_layout(
                    title="1. Tương quan Nguồn phát Solar PV & Nhu cầu Phụ tải (kW)",
                    yaxis_title="Công suất (kW)", height=320,
                    margin=dict(l=20, r=20, t=50, b=20),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                )
                st.plotly_chart(fig1, use_container_width=True)

            with chart_col2:
                fig2 = go.Figure()
                fig2.add_trace(go.Scatter(x=df["Timestamp"], y=df["P_Load_kW"], name="Phụ tải gốc (kW)", line=dict(color="#FF4B4B", width=2)))
                fig2.add_trace(go.Scatter(x=df["Timestamp"], y=df["P_Grid_kW"], name="Lưới điện PCC (kW)", line=dict(color="#00FFAA", width=2.5)))
                fig2.update_layout(
                    title="2. Hiệu quả Cắt đỉnh: Phụ tải gốc & Công suất Lưới PCC (kW)",
                    yaxis_title="Công suất (kW)", height=320,
                    margin=dict(l=20, r=20, t=50, b=20),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                )
                st.plotly_chart(fig2, use_container_width=True)

            chart_col3, chart_col4 = st.columns(2)

            with chart_col3:
                fig3 = make_subplots(specs=[[{"secondary_y": True}]])
                fig3.add_trace(go.Scatter(x=df["Timestamp"], y=df["P_BESS_kW"], name="BESS P_AC (kW)", line=dict(color="#00BFFF", width=2.5)), secondary_y=False)
                fig3.add_trace(go.Scatter(x=df["Timestamp"], y=df["SOC"], name="SOC (%)", line=dict(color="#32CD32", width=3)), secondary_y=True)
                fig3.update_layout(
                    title="3. Đáp ứng Công suất BESS (kW) & Trạng thái Sạc SOC (%)",
                    height=320, margin=dict(l=20, r=20, t=50, b=20),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                )
                fig3.update_yaxes(title_text="Công suất BESS (kW)", secondary_y=False)
                fig3.update_yaxes(title_text="SOC (%)", range=[0, 100], secondary_y=True)
                st.plotly_chart(fig3, use_container_width=True)

            with chart_col4:
                fig4 = make_subplots(specs=[[{"secondary_y": True}]])
                fig4.add_trace(go.Scatter(x=df["Timestamp"], y=df["I_DC"].abs(), name="Biên độ Dòng |I_DC| (A)", line=dict(color="#DA70D6", width=2)), secondary_y=False)
                fig4.add_trace(go.Scatter(x=df["Timestamp"], y=df["Temp_C"], name="Nhiệt độ Pin (°C)", line=dict(color="#FFA500", width=2.5)), secondary_y=True)
                fig4.update_layout(
                    title="4. Tương quan Dòng điện |I_DC| (A) & Phát nhiệt Pin (°C)",
                    height=320, margin=dict(l=20, r=20, t=50, b=20),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                )
                fig4.update_yaxes(title_text="Dòng điện |I_DC| (A)", secondary_y=False)
                fig4.update_yaxes(title_text="Nhiệt độ (°C)", secondary_y=True)
                st.plotly_chart(fig4, use_container_width=True)

            with open(CSV_FILENAME, "rb") as file_csv:
                st.download_button(
                    label="📥 Tải xuống Bộ dữ liệu Lịch sử (CSV) phục vụ Huấn luyện AI (Chương 3 & 4)",
                    data=file_csv,
                    file_name=CSV_FILENAME,
                    mime="text/csv"
                )

    except Exception as e:
        st.warning("⚠️ Đang chờ kết nối tới OPC UA Server... Hãy chắc chắn bạn đã chạy lệnh `python opcua_server.py` ở một cửa sổ Terminal khác.")
        st.caption(f"Chi tiết kỹ thuật: `{type(e).__name__}: {e}`")


@st.fragment(run_every=SimulationConfig.SCADA_REFRESH_SEC)
def render_scada_live_auto():
    _render_scada_live_panel()


def _trigger_qa_scenario(scenario_code: str):
    try:
        send_admin_command(
            {"Sim_Scenario": scenario_code, "Trigger_Scenario_Init": True},
            "TRIGGER_SCENARIO",
            f"Kích hoạt kịch bản {scenario_code}",
        )
    except Exception as e:
        st.error(f"Không thể kích hoạt kịch bản: {e}")


if user_is_admin:
    tab_monitor, tab_audit = st.tabs(["📊 Giám sát & Điều khiển QA", "📜 Nhật ký Vận hành (Audit Log)"])
    with tab_monitor:
        st.markdown("### 🧪 Bảng Nút Nhấn Giả Lập Kịch Bản Thực Tế (Chỉ dành cho Admin)")
        sc_col1, sc_col2, sc_col3, sc_col4 = st.columns(4)
        with sc_col1:
            if st.button("🟢 0. Vận hành Bình thường (Normal)", use_container_width=True):
                _trigger_qa_scenario("NORMAL")
            if st.button("🔋 1. Cạn kiệt Pin (SOC = 5%)", use_container_width=True):
                _trigger_qa_scenario("SCENARIO_1_DEEP_DISCHARGE")
        with sc_col2:
            if st.button("⚡ 2. Sụt áp DC (SOC=15%, I=300A)", use_container_width=True):
                _trigger_qa_scenario("SCENARIO_2_DC_UNDERVOLTAGE")
            if st.button("🔥 3. Quá nhiệt > 55°C (Thermal Trip)", use_container_width=True):
                _trigger_qa_scenario("SCENARIO_3_THERMAL_RUNAWAY")
        with sc_col3:
            if st.button("🚨 4. Quá tải 500kW + Sụt áp 0.85pu", use_container_width=True):
                _trigger_qa_scenario("SCENARIO_4_OVERLOAD_GRID_SAG")
            if st.button("☀️ 5. Quá áp Sạc DC (V_DC > 850V)", use_container_width=True):
                _trigger_qa_scenario("SCENARIO_5_DC_OVERVOLTAGE")
        with sc_col4:
            if st.button("☁️ 6. Mây che đột ngột (Ramp Test)", use_container_width=True):
                _trigger_qa_scenario("SCENARIO_6_CLOUD_TRANSIENT")

        if auto_refresh:
            render_scada_live_auto()
        else:
            _render_scada_live_panel()

    with tab_audit:
        st.subheader("📜 Nhật ký Thao tác Vận hành (SCADA Audit Log)")
        st.caption("Tự động ghi nhận mọi thao tác đăng nhập, đóng/cắt hòa lưới, đóng/cắt pin, thay đổi thông số và Reset Trip.")
        df_audit = read_audit_log(limit=100)
        if df_audit.empty:
            st.info("Chưa có bản ghi nhật ký nào.")
        else:
            st.dataframe(df_audit, use_container_width=True, hide_index=True)
else:
    if auto_refresh:
        render_scada_live_auto()
    else:
        _render_scada_live_panel()
