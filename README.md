# Phát triển Hệ thống Phân tích và Dự báo Vận hành Hệ thống Lưu trữ Năng lượng BESS bằng Trí tuệ Nhân tạo

> **Đồ án 2 — Khoa Điện – Điện tử, Trường ĐH Bách Khoa – ĐHQG TP.HCM**  
> **Giảng viên hướng dẫn:** TS. Trương Đình Châu  
> **Sinh viên thực hiện:** Cao Thanh Phong (`2312611`) & Nguyễn Hoàng Phong (`2312622`)  
> **Báo cáo PDF hoàn chỉnh:** [`Báo cáo/Bao_cao_do_an_2.pdf`](Báo%20cáo/Bao_cao_do_an_2.pdf)

---

## 1. Giới thiệu tổng quan

Dự án xây dựng một hệ thống **Digital Twin – EMS – OPC UA – SCADA – AI** hoàn chỉnh cho trạm lưu trữ năng lượng Pin LFP quy mô thương mại – công nghiệp (**504 kWh / 700 Ah / 720 Vdc**), kết nối bộ biến tần hai chiều **PCS 250 kVA (200 kW / 150 kVAr)**, hệ thống **Solar PV 210 kWp** và phụ tải **110–240 kW** tại điểm đấu nối chung (**PCC**).

### Tính năng chính
- **Mô hình vật lý BESS (`bess_model.py`):**
  - Mô hình điện tương đương **OCV** – $R_{\mathrm{int}}$ nội suy theo SOC, giải phương trình bậc hai dòng DC $I_{\mathrm{DC}}$ chính xác.
  - Mô hình nhiệt tập trung (Lumped Thermal) có quạt/điều hòa HVAC, nhiệt sự cố $Q_{\text{fault}}$ và cô lập nhiệt khi chạm chập.
  - Suy hao dung lượng SOH theo chu kỳ và lịch; 4 chế độ thời tiết (`45%` nắng đẹp, `28%` mây rải rác, `15%` u ám, `12%` **mưa dầm/âm u** 6–18%).
  - Giới hạn PCS 250 kVA ưu tiên công suất tác dụng $P$, tốc độ biến thiên (*Ramp-rate*) $60\text{ kW/phút}$ và đồng hồ đo đếm PCC.
- **Thuật toán điều khiển EMS & Bảo vệ (`bess_controller.py`):**
  - Chế độ **AUTO**, **MANUAL** và **AI-AUTO**.
  - **Cắt đỉnh phụ tải (Peak Shaving)** tại ngưỡng `120 kW`, **Sạc giờ thấp điểm (TOU)** `00:00–05:00` có vùng trễ **Hysteresis 2%** chống chattering, và **Hỗ trợ điện áp lưới (Volt-VAr Droop)** theo IEEE 1547.
  - Bảo vệ cứng đa tầng: Interlock biên SOC (`10%–90%`), quá/thấp áp DC (`600–850 V`), quá nhiệt latched trip (`> 55°C`), và **DC Auto-Reclosing Lockout** sau 3 lần đóng lại thất bại.
- **Truyền thông Công nghiệp OPC UA (`opcua_server.py`):**
  - Triển khai bằng thư viện bất đồng bộ `asyncua` trên `opc.tcp://127.0.0.1:4840/freeopcua/server/` với **38 Tag** chuẩn hóa (Đo lường, Bảo vệ, KPI, AI và Điều khiển).
- **Giao diện SCADA/HMI & Bảo mật RBAC (`scada_dashboard.py`, `scada_auth.py`):**
  - Giao diện web thời gian thực bằng `Streamlit` + `Plotly`, đọc lô `await client.read_values(...)` (~16.6 ms) và làm mới cục bộ `@st.fragment(run_every=1.0)`.
  - Phân quyền truy cập **RBAC** (`admin` / `viewer`) với mật khẩu băm **PBKDF2-HMAC-SHA256** (100.000 vòng), chặn quyền ở cả UI lẫn Backend.
  - Đóng/cắt **Hòa lưới (Islanded)** và **Pin DC (Isolated)** mô phỏng, chỉnh tốc độ mô phỏng **`1x / 10x / 30x / 120x`**, và ghi **Nhật ký Kiểm toán (`scada_audit_log.csv`)**.
- **Phân hệ AI Phân tích & Dự báo (`bess_ai_engine.py`, `train_ai_models.py`, `evaluate_ai_baselines.py`):**
  - 3 mô hình `scikit-learn` (19 đặc trưng vật lý + đạo hàm chuẩn hóa theo `dt_sec`): Dự báo ngắn hạn `+30 phút` (Solar PV & Phụ tải), Phân loại sự cố `Alarm_Code 0–4`, và **Cảnh báo sớm sự cố 16 phút**.
  - Kiến trúc an toàn 3 lớp (**Defense-in-Depth**): `40–70%` (`ADVISORY`), `70–90%` (`PRE_DERATING` còn `65%`), `≥ 90%` + Khóa xác nhận mô phỏng (`PREVENTIVE_SHUTDOWN`), không vượt quyền lớp bảo vệ cứng và không tự ý Reset.

---

## 2. Cấu trúc thư mục

| Tệp / Thư mục | Vai trò chính |
| :--- | :--- |
| `bess_model.py` | Mô hình vật lý Pin LFP (**OCV** – $R_{\mathrm{int}}$, nhiệt, SOH), PCS 250 kVA, PCC Meter, PV/Load |
| `bess_controller.py` | Bộ điều khiển EMS (Peak Shaving, TOU, Volt-VAr), bảo vệ cứng, Auto-Reclosing Lockout |
| `bess_simulator.py` | Động cơ mô phỏng hợp nhất `BESSSimulator` (chế độ Hòa lưới/Độc lập, Cô lập Pin, 6 kịch bản sự cố) |
| `bess_ai_engine.py` | Bộ suy luận AI thời gian thực (19 đặc trưng) và logic an toàn 3 lớp *Defense-in-Depth* |
| `opcua_server.py` | Máy chủ OPC UA (`asyncua`, Port 4840, 38 Tag) kết nối trực tiếp Simulator + AI Engine |
| `scada_dashboard.py` | Giao diện SCADA/HMI (`Streamlit` + `Plotly`), RBAC, Audit Log, điều chỉnh tốc độ mô phỏng |
| `scada_auth.py` | Xác thực PBKDF2-HMAC-SHA256, quản lý phân quyền `admin/viewer` và ghi `scada_audit_log.csv` |
| `generate_ai_dataset.py` | Sinh tập dữ liệu mô phỏng 30 ngày (`21.600` mẫu, chu kỳ 2 phút) có kịch bản thời tiết & sự cố |
| `train_ai_models.py` | Huấn luyện & đánh giá 3 mô hình AI theo chia chuỗi thời gian 24/6 ngày, lưu vào `models/` |
| `evaluate_ai_baselines.py` | Đối chiếu AI với mô hình Cơ sở (Persistence, Luật ngưỡng tĩnh) và kiểm chứng kẹp biên vật lý PV ban đêm |
| `plot_ai_dataset.py` | Xuất 4 đồ thị phân tích EDA, chuỗi 3 ngày và báo cáo vận hành 1 tháng (`30 ngày`) |
| `sim_verification_and_plots.py` | Kiểm chứng toán học V&V (cân bằng công suất, đếm Coulomb) và xuất biểu đồ chuẩn 22 giờ |
| `test_bess_qa.py` | Bộ kiểm thử tự động `unittest` gồm **13 test case** phủ toàn bộ logic vật lý, bảo vệ, RBAC và AI |
| `models/` | Các file mô hình AI đã huấn luyện sẵn (`.joblib`) và báo cáo chỉ số (`ai_metrics.json`) |
| `Báo cáo/Bao_cao_do_an_2.pdf` | Báo cáo Đồ án 2 bản PDF hoàn chỉnh (29 trang, biên dịch XeLaTeX) |

---

## 3. Cài đặt môi trường

Yêu cầu **Python 3.10+** (dự án được kiểm thử trên Python 3.13, Windows).

```powershell
# 1. Tạo và kích hoạt môi trường ảo
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Cài đặt các thư viện phụ thuộc
pip install -r requirements.txt
```

---

## 4. Hướng dẫn vận hành nhanh

Mở **2 cửa sổ Terminal** tại thư mục gốc của dự án:

### Terminal 1 — Khởi động OPC UA Server
```powershell
.\.venv\Scripts\python.exe opcua_server.py
```
Server sẽ lắng nghe tại `opc.tcp://127.0.0.1:4840/freeopcua/server/`.

### Terminal 2 — Khởi động giao diện SCADA/HMI
```powershell
.\.venv\Scripts\streamlit.exe run scada_dashboard.py
```
Trình duyệt sẽ mở tại `http://localhost:8501`.

### Tài khoản đăng nhập demo
| Tài khoản | Mật khẩu | Vai trò | Quyền hạn |
| :--- | :--- | :--- | :--- |
| `admin` | `admin123` | **Quản trị viên (Admin)** | Toàn quyền đóng/cắt Hòa lưới & Pin DC, đổi chế độ (`AUTO/MANUAL/AI-AUTO`), chỉnh ngưỡng, tốc độ mô phỏng, bơm sự cố, Reset Trip, xem Audit Log |
| `viewer` | `viewer123` | **Người xem (Viewer)** | Chỉ giám sát thông số & biểu đồ thời gian thực (Read-Only), bị chặn mọi thao tác điều khiển ở cả giao diện và Backend |

> **Mẹo trình diễn AI Cảnh báo sớm:** Đăng nhập `admin`, chọn tốc độ mô phỏng **`10x (1s = 10s)`** trên thanh bên, chuyển sang chế độ `AUTO` (hoặc `AI-AUTO`) rồi bấm kích hoạt **Kịch bản 3 (Quá nhiệt > 55°C)** để quan sát AI tăng xác suất cảnh báo và tự động kích hoạt `PRE_DERATING` $\to$ `PREVENTIVE_SHUTDOWN` trước ngưỡng cắt cứng.

---

## 5. Kiểm thử tự động & Tái lập kết quả

```powershell
# Chạy toàn bộ 13 kiểm thử tự động (QA & Safety Verification)
.\.venv\Scripts\python.exe -m unittest -v test_bess_qa.py

# Chạy kiểm chứng toán học V&V và xuất lại biểu đồ chuẩn 22 giờ
.\.venv\Scripts\python.exe sim_verification_and_plots.py

# Đối chiếu 3 mô hình AI với Baseline (Persistence & Luật ngưỡng tĩnh) + Kẹp biên PV ban đêm
.\.venv\Scripts\python.exe evaluate_ai_baselines.py

# (Tùy chọn) Sinh lại dữ liệu 30 ngày và huấn luyện lại 3 mô hình AI
.\.venv\Scripts\python.exe generate_ai_dataset.py
.\.venv\Scripts\python.exe train_ai_models.py
```

---

## 6. Tóm tắt kết quả đạt được

| Hạng mục | Chỉ số đo được | Đánh giá |
| :--- | :--- | :--- |
| **Kiểm chứng V&V (Cân bằng công suất)** | Sai số cực đại $2.84 \times 10^{-14}\text{ kW}$, Coulomb $8.86 \times 10^{-8}\%$ | Đạt chính xác số học |
| **Kiểm thử tự động (`test_bess_qa.py`)** | **13 / 13 PASS** (6 kịch bản sự cố, TOU, Lockout, RBAC, AI) | Đạt 100% |
| **AI Cảnh báo sớm sự cố 16 phút** | `ROC-AUC = 0.9597`, `Recall = 90.91%` (`20/22`), `FAR = 0.40%` | Tăng **+27.3% Recall** so với luật ngưỡng tĩnh (`63.64%`) |
| **AI Phân loại sự cố (`Alarm_Code 0–4`)** | `Macro F1 = 0.9629` | Đạt |
| **AI Dự báo `+30 phút`** | PV + kẹp biên đêm (`05:30–18:30`): `MAE = 5.74 kW` ($R^2 = 0.9282$); Phụ tải: `MAE = 15.70 kW` | Giảm **19.4% MAE** (PV) & **21.6% MAE** (Load) so với Persistence |
| **Độ trễ thời gian thực (Loop + OPC UA)** | Server + 3 AI: `~110 ms` ($p_{95} \le 145\text{ ms}$); đọc lô `asyncua`: `16.64 ms` | Đạt KPI chu kỳ `1.0 s` |
