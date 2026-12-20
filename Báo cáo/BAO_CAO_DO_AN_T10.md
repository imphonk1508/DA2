<div align="center">

**ĐẠI HỌC QUỐC GIA TP. HỒ CHÍ MINH**
**TRƯỜNG ĐẠI HỌC BÁCH KHOA**
**KHOA ĐIỆN – ĐIỆN TỬ**

---

# BÁO CÁO ĐỒ ÁN CHUYÊN NGÀNH / LUẬN VĂN (MÃ ĐỀ TÀI: T10)

## MÔ PHỎNG HỆ THỐNG LƯU TRỮ NĂNG LƯỢNG PIN (BESS), THIẾT KẾ THUẬT TOÁN ĐIỀU KHIỂN P/Q–SOC VÀ XÂY DỰNG HỆ THỐNG GIÁM SÁT SCADA QUA GIAO THỨC OPC UA

*(Mở rộng: Cắt đỉnh phụ tải Peak Shaving, hỗ trợ điện áp Volt-VAr, phân quyền RBAC và lớp AI hỗ trợ dự báo – cảnh báo sớm)*

---

**Giảng viên hướng dẫn:** TS. Trương Đình Châu

**Sinh viên thực hiện:**
1. Cao Thanh Phong — MSSV: `2312611`
2. Nguyễn Hoàng Phong — MSSV: `2312622`

**TP. Hồ Chí Minh, tháng 12 năm 2026**

</div>

---

## MỤC LỤC

- [PHẦN MỞ ĐẦU](#phần-mở-đầu)
- [CHƯƠNG 1: TỔNG QUAN VỀ HỆ THỐNG BESS, SCADA OPC UA VÀ KIẾN TRÚC TỔNG THỂ](#chương-1-tổng-quan-về-hệ-thống-bess-scada-opc-ua-và-kiến-trúc-tổng-thể)
- [CHƯƠNG 2: MÔ HÌNH HÓA HỆ THỐNG BESS VÀ THIẾT KẾ LOGIC ĐIỀU KHIỂN P/Q–SOC](#chương-2-mô-hình-hóa-hệ-thống-bess-và-thiết-kế-logic-điều-khiển-pqsoc)
- [CHƯƠNG 3: THIẾT KẾ HỆ THỐNG OPC UA, GIAO DIỆN SCADA VÀ LỚP MỞ RỘNG AI](#chương-3-thiết-kế-hệ-thống-opc-ua-giao-diện-scada-và-lớp-mở-rộng-ai)
- [CHƯƠNG 4: KẾT QUẢ MÔ PHỎNG, KIỂM CHỨNG VÀ ĐÁNH GIÁ HỆ THỐNG](#chương-4-kết-quả-mô-phỏng-kiểm-chứng-và-đánh-giá-hệ-thống)
- [KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN](#kết-luận-và-hướng-phát-triển)
- [TÀI LIỆU THAM KHẢO](#tài-liệu-tham-khảo)
- [PHỤ LỤC](#phụ-lục)

---

# PHẦN MỞ ĐẦU

## 1. Tính cấp thiết của đề tài
Sự phát triển mạnh mẽ của các nguồn năng lượng tái tạo phân tán, đặc biệt là điện mặt trời mái nhà (Solar PV) tại các nhà xưởng và tòa nhà thương mại, mang lại lợi ích lớn về môi trường và chi phí năng lượng nhưng đồng thời đặt ra nhiều thách thức kỹ thuật: công suất phát biến thiên nhanh theo mây che và thời tiết, hiện tượng phát ngược công suất dư buổi trưa, trong khi nhu cầu phụ tải đạt đỉnh vào buổi tối. Hệ thống lưu trữ năng lượng Pin (**BESS — Battery Energy Storage System**) là giải pháp then chốt giúp hấp thụ năng lượng dư, cắt đỉnh phụ tải (*Peak Shaving*), dịch chuyển phụ tải theo biểu giá (*TOU*), và hỗ trợ ổn định điện áp lưới (*Volt-VAr*).

Tuy nhiên, vận hành một trạm BESS quy mô hàng trăm kWh đòi hỏi sự phối hợp chặt chẽ giữa mô hình điện–nhiệt của tổ hợp pin, bộ biến tần hai chiều (PCS), đồng hồ đo đếm tại điểm đấu nối chung (PCC Meter), các lớp bảo vệ an toàn chống sụt/quá áp DC và quá nhiệt, cùng một hệ thống giám sát – điều khiển chuẩn công nghiệp (**SCADA** kết nối qua **OPC UA**). Việc xây dựng một bản sao số (**Digital Twin**) cho phép kiểm thử toàn diện các chế độ vận hành và kịch bản sự cố cực đoan trước khi triển khai thực tế mang lại ý nghĩa khoa học và thực tiễn cao.

## 2. Mục tiêu nghiên cứu
Bám sát yêu cầu của **đề tài T10**, đồ án đặt ra các mục tiêu cụ thể:
1. Xây dựng mô hình mô phỏng trạm BESS (`504 kWh / 250 kVA`) đầy đủ các thành phần: trạng thái sạc `SOC`, suy hao sức khỏe `SOH`, công suất sạc/xả, công suất tác dụng/phản kháng `P/Q`, bộ biến tần `PCS`, đồng hồ đo đếm tại `PCC` và hệ thống giới hạn vận hành an toàn.
2. Thiết kế thuật toán điều khiển `P/Q–SOC` ở cả chế độ tự động (`AUTO`) và thủ công (`MANUAL`), mở rộng chức năng **cắt đỉnh phụ tải (Peak Shaving)**, **sạc giờ thấp điểm (TOU)** và **hỗ trợ điện áp lưới (Volt-VAr Droop)**.
3. Xây dựng máy chủ truyền thông công nghiệp **OPC UA Server** và giao diện giám sát – điều khiển **SCADA/HMI** có phân quyền truy cập (RBAC), đóng/cắt thiết bị thực tế trên mô phỏng và ghi nhật ký kiểm toán (*Audit Log*).
4. Mở rộng xây dựng **lớp AI hỗ trợ giám sát** (dự báo ngắn hạn 30 phút và cảnh báo sớm sự cố 16 phút) hoạt động dưới lớp bảo vệ cứng theo kiến trúc an toàn 3 lớp (*Defense-in-Depth*).

## 3. Đối tượng, phạm vi nghiên cứu và lựa chọn công nghệ
* **Đối tượng nghiên cứu:** Trạm lưu trữ năng lượng pin Lithium Iron Phosphate (LFP) quy mô thương mại – công nghiệp (C&I): `504 kWh (700 Ah, 720 Vdc)` ghép nối PCS hai chiều `250 kVA / 200 kW / 150 kVAr`, tích hợp giàn Solar PV `210 kWp` và phụ tải nhà xưởng `110 – 240 kW`.
* **Phạm vi nghiên cứu:** Mô phỏng số theo chu kỳ rời rạc (mặc định `120 giây/bước`, hỗ trợ chỉnh tốc độ `1x / 10x / 30x / 120x` khi trình diễn), kết nối cục bộ qua giao thức OPC UA (`opc.tcp://127.0.0.1:4840`).
* **Lý do lựa chọn công nghệ Python:** Trong yêu cầu đề tài T10 cho phép chọn `C#/Python Simulator, OPC UA, SCADA`, nhóm chọn hệ sinh thái **Python** vì: (i) thư viện **`asyncua`** (*opcua-asyncio*) triển khai đầy đủ chuẩn OPC UA bất đồng bộ trên `asyncio`; (ii) `NumPy` / `Pandas` cho tốc độ tính toán vật lý và xử lý chuỗi thời gian 21.600 mẫu rất nhanh; (iii) `Streamlit` + `Plotly` cho phép xây dựng giao diện SCADA HMI tương tác trực quan, hỗ trợ làm mới cục bộ `@st.fragment`; và (iv) dễ dàng tích hợp lớp mở rộng Machine Learning bằng `scikit-learn`.

## 4. Tiêu chí đánh giá thành công (KPIs)

| Hạng mục | Chỉ tiêu KPI mục tiêu | Phương pháp kiểm chứng |
| :--- | :--- | :--- |
| **Kiểm chứng số học (Verification)** | Sai số cân bằng nút PCC $< 10^{-9}\text{ kW}$; sai số đếm Coulomb $< 10^{-5}\%$ | Kịch bản 22h chuẩn, đối chiếu phương trình gốc |
| **Điều khiển P/Q–SOC & Bảo vệ** | Cắt đỉnh PCC giữ quanh `120 kW`; kẹp biên `S_max = 250 kVA`; `100%` pass test tự động | Bộ 13 test case tự động (6 kịch bản QA, Lockout, Breaker, RBAC) |
| **Hiệu năng OPC UA & SCADA** | Chu kỳ cập nhật SCADA ổn định `1.0 s`; độ trễ đọc lô `asyncua` + suy luận `< 200 ms` (`p95`) | Đo thực nghiệm độ trễ `mean / p95` tại `1x, 10x, 30x, 120x` |
| **Lớp mở rộng AI** | Cảnh báo sớm `16 phút`: `ROC-AUC > 0.90`, `Recall > 85%`; Dự báo PV `+30p`: `R² > 0.85` | Đánh giá trên tập Test độc lập 6 ngày cuối (`4.317` mẫu) |

## 5. Bố cục báo cáo
Báo cáo gồm 4 chương chính: **Chương 1** trình bày tổng quan BESS, tiêu chuẩn kỹ thuật, OPC UA – SCADA và kiến trúc tổng thể hệ thống; **Chương 2** trình bày mô hình toán học BESS, Meter PCC và thuật toán điều khiển P/Q–SOC cùng lớp bảo vệ; **Chương 3** trình bày thiết kế OPC UA Server (`asyncua`), SCADA/HMI phân quyền RBAC và lớp mở rộng AI; **Chương 4** trình bày kết quả kiểm chứng, kiểm thử tự động, đánh giá hiệu năng AI và đo độ trễ thời gian thực; cuối cùng là **Kết luận**, **Tài liệu tham khảo** và **Phụ lục**.

---

# CHƯƠNG 1: TỔNG QUAN VỀ HỆ THỐNG BESS, SCADA OPC UA VÀ KIẾN TRÚC TỔNG THỂ

## 1.1. Tổng quan về hệ thống lưu trữ năng lượng Pin (BESS)
Hệ thống lưu trữ năng lượng Pin (BESS) là tổ hợp chuyển đổi năng lượng hai chiều cho phép tích trữ điện năng dưới dạng hóa năng (sạc) và phát ngược trở lại lưới điện hoặc phụ tải (xả) khi cần thiết. Trong lưới điện phân phối tích hợp năng lượng tái tạo, BESS đảm nhiệm các chức năng cốt lõi:
* **Điều khiển công suất tác dụng – phản kháng (`P/Q–SOC Control`):** Đáp ứng lệnh đặt công suất hai chiều trong phạm vi định mức của bộ biến tần và trạng thái sạc cho phép của pin.
* **Cắt đỉnh phụ tải (*Peak Shaving*):** Tự động xả khi nhu cầu phụ tải ròng vượt ngưỡng hợp đồng công suất, giúp giảm tiền công suất cực đại và giảm quá tải máy biến áp.
* **Dịch chuyển phụ tải theo biểu giá (*TOU Arbitrage*):** Sạc từ nguồn điện mặt trời dư buổi trưa hoặc từ lưới vào giờ thấp điểm ban đêm (`00:00 – 05:00`) để xả vào giờ cao điểm buổi tối.
* **Hỗ trợ điện áp lưới (*Volt-VAr Droop*):** Bơm hoặc hấp thụ công suất phản kháng $Q$ khi điện áp tại điểm đấu nối chung PCC lệch khỏi vùng chết cho phép.

## 1.2. Cấu trúc trạm BESS công nghiệp và các tiêu chuẩn kỹ thuật tham chiếu
Một trạm BESS thương mại – công nghiệp (C&I) gồm 4 phân hệ chính: **Tổ hợp Pin (Battery Pack LFP)**, **Hệ thống quản lý Pin (BMS)**, **Bộ biến tần chuyển đổi công suất hai chiều (PCS)**, **Đồng hồ đo đếm tại điểm đấu nối chung (PCC Meter)** và **Hệ thống quản lý năng lượng (EMS)**.

Các thông số thiết kế và giới hạn an toàn trong đồ án được tham chiếu từ các tiêu chuẩn kỹ thuật quốc tế và quy định Việt Nam:
* **IEEE 1547-2018:** Tiêu chuẩn kết nối nguồn phân tán vào lưới điện (đặc tuyến Volt-VAr có vùng chết $\pm 1\%$, ưu tiên công suất tác dụng P-Priority trong đường tròn $S_{\max}$).
* **IEC 62933 / IEC 62620 / IEEE 1679:** Tiêu chuẩn thiết kế, vận hành và đánh giá vòng đời hệ thống lưu trữ năng lượng (dải vận hành `SOC 10% – 90%`, ngưỡng thay thế cuối vòng đời `SOH_min = 70%`).
* **UL 9540A / NFPA 855:** Tiêu chuẩn an toàn cháy nổ và bảo vệ nhiệt BESS (giảm tải nhiệt từ `45°C`, cắt khẩn cấp chốt cứng `Latched Trip` ở `55°C`).
* **IEC 61508:** Nguyên lý an toàn chức năng phân tầng bảo vệ (*Defense-in-Depth*).
* **Thông tư 39/2015/TT-BCT:** Quy định hệ thống điện phân phối Việt Nam (hệ số công suất phụ tải $\cos\varphi \ge 0.90$, đồ án chọn thiết kế $\cos\varphi = 0.95$).

## 1.3. Giao thức OPC UA và hệ thống SCADA/HMI phân quyền
**OPC UA (Open Platform Communications Unified Architecture — IEC 62541)** là chuẩn truyền thông công nghiệp độc lập nền tảng, tổ chức dữ liệu theo mô hình hướng đối tượng (*Address Space* gồm Object, Variable, NodeId, Namespace). Trong đồ án, phía máy chủ và máy khách đều được triển khai thống nhất bằng thư viện **`asyncua` (`opcua-asyncio`)** chạy bất đồng bộ trên nền `asyncio`.

Phía trên OPC UA Server là giao diện **SCADA/HMI** cho phép trực quan hóa dữ liệu thời gian thực, theo dõi cảnh báo, lưu lịch sử vận hành và thực hiện điều khiển từ xa. Để đảm bảo an toàn vận hành công nghiệp, hệ thống áp dụng kiểm soát truy cập theo vai trò (**RBAC — Role-Based Access Control**) tách biệt người giám sát chỉ xem (`viewer`) và kỹ sư vận hành (`admin`), kết hợp ghi **Nhật ký kiểm toán (*Audit Log*)** cho mọi thao tác tác động lên thiết bị.

## 1.4. Tổng quan lớp mở rộng AI hỗ trợ giám sát BESS
Bên cạnh lớp điều khiển quy tắc và bảo vệ cứng, việc bổ sung một lớp **Trí tuệ nhân tạo (Machine Learning)** hoạt động ở tầng hỗ trợ giám sát mang lại hai lợi ích thực tiễn: (i) dự báo trước `30 phút` diễn biến phụ tải `P_Load` và điện mặt trời `P_PV` giúp người vận hành chủ động điều độ; và (ii) nhận diện sớm các dấu hiệu bất thường về độ dốc tăng nhiệt $\Delta T/\Delta t$, độ sụt áp $\Delta V_{\text{DC}}$ và nội trở ước lượng để phát **cảnh báo sớm `16 phút`** trước khi rơ-le cứng phải cắt khẩn cấp.

## 1.5. Phân tích yêu cầu đề tài T10 và Kiến trúc tổng thể hệ thống
Đối chiếu trực tiếp yêu cầu đề tài **T10**, hệ thống bao phủ toàn bộ lõi bắt buộc (`BESS simulator + P/Q/SOC control + OPC UA + SCADA dashboard`) và mở rộng theo đúng định hướng đề tài:
* **Lựa chọn mở rộng Peak Shaving + Volt-VAr thay vì Frequency Support (P–f):** Do đối tượng mô phỏng là trạm BESS quy mô C&I (`504 kWh / 250 kVA`) đấu nối vào lưới phân phối có tích hợp Solar PV `210 kWp`, hai bài toán có ý nghĩa thực tế nhất tại điểm đấu nối PCC là **cắt đỉnh công suất tác dụng (`Peak Shaving`)** và **ổn định điện áp nút cục bộ (`Volt-VAr`)**. Chức năng *Frequency Support (P–f)* thường chỉ phát huy hiệu quả ở lưới truyền tải lớn hoặc microgrid độc lập có mô hình quán tính máy phát đồng bộ, nên được định hướng cho giai đoạn phát triển tiếp theo.

```mermaid
flowchart LR
    subgraph Plant["Lớp Mô phỏng Vật lý & Đo đếm (Plant)"]
        ENV["Môi trường: Solar PV 210 kWp<br/>Phụ tải 110-240 kW & 4 Chế độ thời tiết"]
        PCC["Đồng hồ PCC Meter<br/>(P_Grid, Q_Grid, V_pu, cos phi)"]
        BAT["Tổ hợp Pin LFP 504 kWh<br/>(OCV-Rint, Coulomb SOC, Nhiệt, SOH)"]
        PCS["Bộ biến tần PCS 250 kVA<br/>(P/Q 4 góc phần tư, Ramp-rate)"]
    end

    subgraph Control["Lớp Điều khiển & Bảo vệ (EMS + Safety)"]
        EMS["Rule-based EMS<br/>(P/Q-SOC, Peak Shaving, TOU, Volt-VAr)"]
        SAFE["Lớp Bảo vệ cứng (Hard Safety)<br/>(Derating, Interlock, Hold-off, Lockout 3x, Trip)"]
        BRK["Máy cắt mô phỏng<br/>(Grid Breaker & Battery Breaker)"]
    end

    subgraph Comm["Lớp Truyền thông & AI"]
        OPC["OPC UA Server (asyncua)<br/>opc.tcp://127.0.0.1:4840<br/>(36 Tags + CSV Logger)"]
        AI["Lớp mở rộng AI (Defense-in-Depth)<br/>(Dự báo 30p + Cảnh báo sớm 16p + Fallback)"]
    end

    subgraph HMI["Lớp Giám sát SCADA/HMI"]
        AUTH["Đăng nhập & RBAC<br/>(PBKDF2-SHA256: Admin / Viewer)"]
        UI["SCADA Dashboard (Streamlit + Plotly)<br/>(Batch read_values, @st.fragment, Audit Log)"]
    end

    ENV --> PCC
    BAT <--> PCS
    PCS <--> PCC
    EMS --> SAFE --> BRK --> PCS
    PCC --> EMS
    BAT --> SAFE
    Control <--> OPC
    Plant --> OPC
    OPC <--> AI
    OPC <--> UI
    AUTH --> UI
```

*Hình 1.1: Sơ đồ kiến trúc tổng thể hệ thống Digital Twin BESS – OPC UA – SCADA – AI (System Context Diagram).*

---

# CHƯƠNG 2: MÔ HÌNH HÓA HỆ THỐNG BESS VÀ THIẾT KẾ LOGIC ĐIỀU KHIỂN P/Q–SOC

## 2.1. Giả định mô hình hóa, thông số định mức và ánh xạ mô-đun

### Giả định và phạm vi đơn giản hóa mô hình
Để đảm bảo cân bằng giữa độ trung thực vật lý và tốc độ tính toán thời gian thực, mô hình áp dụng các giả định:
1. **Mô hình Pin gộp mức Pack:** Tổ hợp pin được mô hình hóa theo **mạch tương đương OCV–$R_{\text{int}}$** (1 nhánh nội trở biến thiên phi tuyến theo SOC), không mô phỏng nhánh RC động lực học quá độ mili-giây và không mô phỏng sai lệch cân bằng điện áp giữa từng cell riêng lẻ.
2. **Mô hình nhiệt 1 nút tập trung (*Lumped Thermal Model*):** Coi khối pin có một nhiệt độ trung bình đồng nhất $T$ với nhiệt dung hiệu dụng $C_{\text{th}}$ và hệ số tản nhiệt HVAC $h_{\text{cool}}$.
3. **Mô hình lưới điện quy đổi tại PCC:** Lưới điện ngoài được đại diện bởi điện áp đơn vị tương đối $V_{\text{pu}}$ biến thiên theo phụ tải ròng và nhiễu AR(1), không giải bài toán trào lưu công suất lưới phân phối nhiều nút.

### Bảng thông số định mức và giới hạn an toàn

| Ký hiệu / Tham số | Giá trị | Đơn vị | Nguồn tham chiếu / Cơ sở thiết kế |
| :--- | :---: | :---: | :--- |
| Dung lượng danh định $C_{\text{nom}}$ / Điện áp $V_{\text{nom}}$ | `700` / `720` | `Ah` / `V` | Cấu hình tủ LFP thương mại `504 kWh` (`225 cell × 3.2 V`, `0.5C`) |
| Ngưỡng trạng thái sạc $\text{SOC}_{\min}$ / $\text{SOC}_{\max}$ | `10` / `90` | `%` | IEC 62933 (độ sâu xả DoD `80%` bảo vệ tuổi thọ pin) |
| Ngưỡng sức khỏe pin $\text{SOH}_{\min}$ | `70` | `%` | IEEE 1679 / IEC 62620 (ngưỡng thay thế End-of-Life) |
| Nhiệt độ giảm tải $T_{\max}$ / Ngắt khẩn cấp $T_{\text{crit}}$ | `45` / `55` | `°C` | UL 9540A / NFPA 855; ngưỡng Reset an toàn `< 50°C` |
| Giới hạn điện áp DC $V_{\text{DC,min}}$ / $V_{\text{DC,max}}$ | `600` / `850` | `V` | Cửa sổ điện áp DC PCS `720 Vdc` (`2.67 – 3.78 V/cell`) |
| Dòng điện DC tối đa $I_{\text{DC,max}}$ | `350` | `A` | Giới hạn tốc độ sạc/xả `0.5C` của tổ hợp `700 Ah` |
| Công suất PCS $S_{\max}$ / $P_{\max}$ / $Q_{\max}$ | `250` / `200` / `150` | `kVA / kW / kVAr` | Datasheet PCS C&I 2 chiều ($\sqrt{200^2+150^2}=250\text{ kVA}$) |
| Hiệu suất chuyển đổi PCS $\eta_{\text{chg}} = \eta_{\text{dis}}$ | `96` | `%` | Hiệu suất biến tần công nghiệp (RTE lý thuyết `~92.2%`) |
| Tốc độ thay đổi công suất (Ramp-rate) | `60` | `kW/phút` | Giảm sốc công suất lưới; Fast Ramp-Down khi Interlock `×5` |
| Ngưỡng cắt đỉnh $P_{\text{peak}}$ / Hệ số công suất tải | `120` / `0.95` | `kW` / – | Thiết kế theo tải nhà xưởng `110–240 kW`; TT 39/2015/TT-BCT |

### Bảng ánh xạ Mô-đun phần mềm và Chức năng

| Mô-đun phần mềm | Chức năng chính |
| :--- | :--- |
| `bess_model.py` | Cấu hình định mức, mô hình vật lý Pin LFP, PCS hai chiều, Meter PCC và Môi trường 4 chế độ thời tiết |
| `bess_controller.py` | Bộ điều khiển EMS (P/Q–SOC, Peak Shaving, TOU Hysteresis, Volt-VAr) và Lớp bảo vệ cứng (Derating, Interlock, Lockout, Trip) |
| `bess_simulator.py` | Lõi mô phỏng thống nhất `BESSSimulator.step()`, nạp 6 kịch bản QA, mô phỏng máy cắt Hòa lưới & Pin DC |
| `opcua_server.py` | Máy chủ OPC UA (`asyncua`), xuất 36 Tag, ghi đệm lịch sử CSV, chạy suy luận AI trực tuyến |
| `scada_auth.py` | Xác thực mật khẩu `PBKDF2-SHA256`, phân quyền RBAC (`admin` / `viewer`), ghi/đọc Audit Log |
| `scada_dashboard.py` | Giao diện SCADA/HMI (`Streamlit` + `Plotly`), đọc lô `asyncua`, làm mới `@st.fragment`, điều khiển tốc độ demo |
| `generate_ai_dataset.py`, `plot_ai_dataset.py` | Sinh dữ liệu 30 ngày (`21.600 mẫu`) và trực quan hóa EDA (3 ngày, 30 ngày, phân bố & tương quan) |
| `train_ai_models.py`, `bess_ai_engine.py` | Huấn luyện 3 mô hình AI (Cảnh báo sớm 16p, Phân loại lỗi, Dự báo 30p) và suy luận 3 lớp an toàn có Fallback |
| `sim_verification_and_plots.py`, `test_bess_qa.py` | Kiểm chứng toán học V&V và bộ 13 test case kiểm thử tự động |

---

## 2.2. Mô hình toán học Tổ hợp Pin LFP (Mô hình mạch tương đương OCV–$R_{\text{int}}$)

### 1. Điện áp hở mạch $\text{OCV}(\text{SOC})$ và Nội trở phân cực $R_{\text{int}}(\text{SOC})$
Với biến trạng thái sạc chuẩn hóa $s = \text{clip}(\text{SOC}/100,\; 0.005,\; 0.995)$, đường cong điện áp hở mạch đặc trưng vùng phẳng ở giữa và độ dốc mạnh tại hai biên (`< 18%` và `> 85%`) của pin LFP được biểu diễn bằng phương trình bán thực nghiệm:

$$\text{OCV}(s) = V_{\text{nom}} + 40(s - 0.5) - 75 e^{-14s} + 75 e^{-14(1-s)} \quad [\text{V}]$$

Nội trở tổng của tổ hợp pin bao gồm nội trở thuần vùng trung tâm $R_{\text{base}} = 0.04\,\Omega$, thành phần phân cực phi tuyến ở vùng biên SOC và thành phần nội trở sự cố $R_{\text{fault}}$ (mặc định bằng $0\,\Omega$ trong vận hành bình thường, chỉ khác $0$ khi tiêm lỗi kiểm thử sụt/quá áp DC):

$$R_{\text{int}}(s) = R_{\text{base}} + R_{\text{fault}} + 0.42 e^{-16(s - 0.05)} + 0.38 e^{-16(0.95 - s)} \quad [\Omega]$$

### 2. Phương trình cân bằng công suất bậc 2 tại cực DC
Gọi $P_{\text{DC}}$ là công suất phía DC quy đổi từ PCS ($P_{\text{DC}} > 0$ khi xả, $P_{\text{DC}} < 0$ khi sạc). Từ định luật Ohm $V_{\text{DC}} = \text{OCV} - I_{\text{DC}} R_{\text{int}}$ và $P_{\text{DC}} = V_{\text{DC}} I_{\text{DC}}$, ta thu được phương trình bậc 2 theo dòng điện $I_{\text{DC}}$:

$$R_{\text{int}} I_{\text{DC}}^2 - \text{OCV}\cdot I_{\text{DC}} + P_{\text{DC}} = 0$$

Nghiệm vật lý (nhánh dòng ổn định) khi biệt thức $\Delta = \text{OCV}^2 - 4 R_{\text{int}} P_{\text{DC}} \ge 0$ là:

$$I_{\text{DC}} = \frac{\text{OCV} - \sqrt{\text{OCV}^2 - 4 R_{\text{int}} P_{\text{DC}}}}{2 R_{\text{int}}}, \qquad V_{\text{DC}} = \text{OCV} - I_{\text{DC}} R_{\text{int}}$$

Trường hợp $\Delta < 0$, dòng điện được giới hạn tại điểm truyền tải công suất cực đại vật lý $I_{\text{DC}} = \text{OCV}/(2 R_{\text{int}})$.

### 3. Đếm Coulomb (SOC), Cân bằng nhiệt và Suy hao SOH
* **Cập nhật SOC (Đếm Coulomb):** Với dung lượng khả dụng thực tế $C_{\text{act}} = C_{\text{nom}} \cdot (\text{SOH}/100)$:
  $$\Delta \text{SOC} = \frac{I_{\text{DC}} \cdot \Delta t}{3600 \cdot C_{\text{act}}} \times 100\%, \qquad \text{SOC}(t) = \text{clip}\big(\text{SOC}(t-1) - \Delta \text{SOC},\; 0,\; 100\big)$$
* **Cân bằng nhiệt động học:** Với nhiệt dung $C_{\text{th}} = 1.8 \times 10^5\text{ J/°C}$, hệ số làm mát HVAC định mức $h_{\text{cool}} = 180\text{ W/°C}$ (hằng số thời gian nhiệt $\tau = C_{\text{th}}/h_{\text{cool}} = 1000\text{ s} \approx 16.7\text{ phút}$), nội trở nhiệt lõi $R_{\text{th}} = R_{\text{int}} - R_{\text{fault}}$ và nguồn nhiệt lỗi $Q_{\text{fault}}$ (mặc định $0\text{ W}$):
  $$T(t) = T(t-1) + \frac{\left(I_{\text{DC}}^2 R_{\text{th}} + Q_{\text{fault}} - h_{\text{cool}}\big(T(t-1) - T_{\text{amb}}\big)\right) \Delta t}{C_{\text{th}}}$$
* **Suy hao SOH bán thực nghiệm (Arrhenius + C-rate):** Với tốc độ dòng $C_{\text{rate}} = |I_{\text{DC}}| / C_{\text{nom}}$:
  $$\Delta \text{SOH} = |\Delta \text{SOC}| \cdot 3\times 10^{-5} \cdot e^{0.035\max(0,\; T - 25)} \cdot \big(1 + 0.5\, C_{\text{rate}}^2\big)$$

---

## 2.3. Mô hình PCS, Đồng hồ đo đếm PCC Meter và Môi trường

### 1. Bộ biến tần hai chiều PCS
Lệnh công suất $P_{\text{cmd}}, Q_{\text{cmd}}$ từ EMS được giới hạn tốc độ thay đổi theo bước thời gian $\Delta t$:
$$\Delta P_{\max} = R_{\text{ramp}} \cdot \frac{\Delta t}{60} \quad (\text{với } R_{\text{ramp}} = 60\text{ kW/phút})$$
Khi chạm khóa liên động (*Interlock*) yêu cầu giảm về `0 kW`, bộ biến tần kích hoạt **Fast Ramp-Down** tăng tốc $\times 5$ lần nhằm giảm nhanh công suất mà không gây cắt đột ngột; riêng khi `Emergency Trip` thì cắt tức thời về $P_{\text{AC}} = 0, Q_{\text{AC}} = 0$ (`FAULT`). Công suất phản kháng được kẹp theo đường tròn biểu kiến (P-Priority):
$$|Q_{\text{AC}}| \le \min\left(Q_{\max},\; \sqrt{\max\big(0,\; S_{\max}^2 - P_{\text{AC}}^2\big)}\right)$$
Quy đổi công suất hai chiều AC $\leftrightarrow$ DC xét hiệu suất $\eta = 0.96$: $P_{\text{DC}} = P_{\text{AC}}/\eta$ khi xả ($P_{\text{AC}} > 0$) và $P_{\text{DC}} = P_{\text{AC}}\cdot\eta$ khi sạc ($P_{\text{AC}} < 0$).

### 2. Đồng hồ đo đếm tại điểm đấu nối chung (PCC Meter)
Tại điểm đấu nối chung PCC, đồng hồ đo đếm xác định công suất tác dụng, phản kháng trao đổi với lưới điện và sai số cân bằng nút:
$$P_{\text{Grid}} = P_{\text{Load}} - P_{\text{PV}} - P_{\text{BESS,AC}}, \qquad Q_{\text{Grid}} = Q_{\text{Load}} - Q_{\text{BESS,AC}}$$
trong đó $Q_{\text{Load}} = P_{\text{Load}} \cdot \tan\varphi$ với $\tan\varphi = 0.3287$ ($\cos\varphi = 0.95$). Khi máy cắt Hòa lưới mở (`Grid Breaker = False`), hệ thống chuyển sang chế độ độc lập (*Islanded*) với $P_{\text{Grid}} = 0, Q_{\text{Grid}} = 0$.

### 3. Mô hình Thời tiết 4 chế độ và Phụ tải ngẫu nhiên có tương quan thời gian
Để bộ dữ liệu vận hành dài hạn sát thực tế khí hậu Việt Nam, môi trường mô phỏng kết hợp quá trình tự hồi quy bậc 1 **AR(1)** cho mây trôi, đóng/cắt phụ tải công nghiệp đột biến ($\pm 10$ đến $\pm 35\text{ kW}$) và **4 chế độ thời tiết theo ngày**:
* **45% Ngày nắng đẹp:** hệ số bức xạ `0.88 – 1.00`, nền nhiệt `+0.5` đến `+4.0°C`.
* **28% Ngày mây rải rác:** hệ số bức xạ `0.60 – 0.85`, nền nhiệt `-1.5` đến `+2.0°C`.
* **15% Ngày u ám nhiều mây:** hệ số bức xạ `0.30 – 0.55`, nền nhiệt `-3.0` đến `+0.5°C`.
* **12% Ngày mưa dầm / không nắng:** chỉ còn **`0.06 – 0.18`** bức xạ khuếch tán (`12 – 43 kW` trên giàn `210 kWp`), nền nhiệt mát `-5.5` đến `-2.5°C`. Các đợt mây đi qua được làm mượt bằng bộ lọc thông thấp bậc 1 ($0.68\,y_{t-1} + 0.32\,u_t$) tránh hiện tượng sụt vuông góc phi vật lý.

---

## 2.4. Thuật toán điều khiển P/Q–SOC và Lớp bảo vệ giới hạn vận hành

### 1. Luật điều khiển EMS (Rule-based / Heuristic EMS)
Trong đồ án, tầng điều độ sử dụng kiến trúc **Rule-based / Heuristic EMS** (không giải bài toán quy hoạch nguyên hỗn hợp MILP theo dự báo toàn ngày) nhằm đảm bảo tính tất định, phản ứng nhanh và dễ kiểm chứng:
* **Khung giờ thấp điểm TOU (`00:00 – 05:00`, khi hòa lưới):** Chỉ cho phép sạc từ lưới (`-85 kW`) hoặc chuyển về `STANDBY (0 kW)`, **cấm xả cắt đỉnh ngược lại** trong giờ sạc. Áp dụng dải trễ **Hysteresis `2%`** (bật sạc khi $\text{SOC} \le \text{SOC}_{\text{TOU}} - 2\%$, dừng khi $\text{SOC} \ge \text{SOC}_{\text{TOU}}$) nhằm triệt tiêu hoàn toàn dao động chattering tại ngưỡng mục tiêu.
* **Khung giờ bình thường & cao điểm:** Tính phụ tải ròng $P_{\text{net}} = P_{\text{Load}} - P_{\text{PV}}$:
  * Nếu $P_{\text{net}} < 0$: sạc toàn bộ điện mặt trời dư ($P_{\text{cmd}} = P_{\text{net}}$).
  * Nếu $P_{\text{net}} > P_{\text{peak}}$ (`120 kW`): xả cắt đỉnh ($P_{\text{cmd}} = P_{\text{net}} - P_{\text{peak}}$).
  * Ngược lại: `STANDBY` ($P_{\text{cmd}} = 0$).
* **Điều khiển Volt-VAr Droop & Kẹp biên P-Priority:** Với độ lệch $\Delta V = 1.0 - V_{\text{pu}}$ và vùng chết $V_{\text{db}} = 0.01\text{ p.u.}$:
  $$Q_{\text{cmd}} = \begin{cases} \text{sign}(\Delta V)\cdot(|\Delta V| - V_{\text{db}})\cdot K_{\text{droop}}, & |\Delta V| > V_{\text{db}} \\ 0, & |\Delta V| \le V_{\text{db}} \end{cases}$$
  Sau đó EMS chủ động kẹp $P_{\text{cmd}} \in [-P_{\max}, P_{\max}]$ và $|Q_{\text{cmd}}| \le \min(Q_{\max}, \sqrt{S_{\max}^2 - P_{\text{cmd}}^2})$ trước khi gửi xuống PCS.

### 2. Lớp bảo vệ giới hạn vận hành (Hard Safety Layer)
1. **Giảm tải mềm (Soft Derating):** Tuyến tính theo SOC trong dải biên `5%` (`10–15%` khi xả, `85–90%` khi sạc) và tuyến tính theo nhiệt độ trong dải `45–55°C`.
2. **Khóa liên động (Interlock) có Hysteresis `2%` & Hold-off `12 phút`:** Khóa xả khi $\text{SOC} \le 10\%$ hoặc $V_{\text{DC}} \le 600\text{ V}$ (chỉ mở lại khi hết `6 bước` Hold-off, $\text{SOC} \ge 12\%$ và $V_{\text{DC}} > 610\text{ V}$); tương tự cho khóa sạc tại $\text{SOC} \ge 90\%$ hoặc $V_{\text{DC}} \ge 850\text{ V}$.
3. **Tự đóng lại có giới hạn (Auto-reclosing Lockout):** Nếu sụt áp hoặc quá áp DC tái diễn **`3 lần` liên tiếp** mà chưa qua đủ thời gian hồi phục (*Reclaim Time* = `8 bước` = `16 phút`), rơ-le chuyển sang **LOCKOUT KHẨN CẤP (`Alarm_Code = 4`)**, yêu cầu kỹ sư kiểm tra và Reset.
4. **Ngắt khẩn cấp chốt cứng (*Latched Emergency Trip*):** Kích hoạt tức thời khi $T \ge 55^\circ\text{C}$, cắt `P = 0, Q = 0` (`FAULT`); từ chối mọi lệnh Reset cho đến khi nhiệt độ hạ xuống dưới `50°C` (biên an toàn `5°C`).

---

# CHƯƠNG 3: THIẾT KẾ HỆ THỐNG OPC UA, GIAO DIỆN SCADA VÀ LỚP MỞ RỘNG AI

## 3.1. Kiến trúc lõi mô phỏng thống nhất
Toàn bộ các thành phần chạy mô phỏng (OPC UA Server, Bộ sinh dữ liệu 30 ngày, Script kiểm chứng V&V và Bộ kiểm thử tự động) đều gọi chung một lõi duy nhất **`BESSSimulator.step()`** theo thứ tự cố định 6 bước trong mỗi chu kỳ $\Delta t$: (1) Cập nhật môi trường $\rightarrow$ (2) Tính lệnh P/Q tại EMS $\rightarrow$ (3) Thực thi PCS & kiểm tra máy cắt Pin DC $\rightarrow$ (4) Cập nhật trạng thái vật lý Pin $\rightarrow$ (5) Quét bảo vệ cứng & Lockout $\rightarrow$ (6) Đo đếm PCC Meter xét máy cắt Hòa lưới. Thiết kế này loại bỏ hoàn toàn sự sai lệch thứ tự vòng lặp giữa môi trường thực thi trực tuyến và môi trường kiểm thử ngoại tuyến.

## 3.2. Thiết kế OPC UA Server (`asyncua`) và quản lý dữ liệu
* **Không gian địa chỉ (*Address Space*):** Máy chủ khởi tạo bằng **`asyncua.Server`** tại endpoint `opc.tcp://127.0.0.1:4840/freeopcua/server/`, đăng ký namespace `http://bess.simulation.vn` (`NamespaceIndex = 2`) và đối tượng gốc `BESS_Station` chứa tổng cộng **36 Tag** (chi tiết tại Phụ lục A), chia thành 4 nhóm: Đo lường điện–nhiệt (18 Tag), KPI năng lượng (3 Tag, gồm hiệu suất chu kỳ RTE hiệu chỉnh theo chênh lệch năng lượng tích trữ $\Delta E_{\text{stored}}$), Tag AI (5 Tag), và Tag điều khiển cho phép ghi (12 Tag: chế độ, P/Q Setpoint, máy cắt Hòa lưới/Pin, ngưỡng cắt đỉnh, TOU Target, **Tốc độ mô phỏng `Ctrl_Sim_Dt_Sec`**, kịch bản QA, Reset Trip, HVAC).
* **Đồng bộ ghi dữ liệu & Xử lý lỗi kết nối:** Lịch sử vận hành được gom vào bộ đệm RAM (`LOG_BUFFER_SIZE = 5` bản ghi) rồi đẩy xuống file CSV trên luồng nền (`asyncio.to_thread`) để không chặn vòng lặp sự kiện `asyncio`. Phía Client thiết lập `timeout = 3.0 s`; nếu Server tạm ngắt, SCADA hiển thị cảnh báo an toàn và tự kết nối lại khi Server hoạt động trở lại.
* **Hạn chế bảo mật truyền thông:** Phiên bản triển khai cục bộ hiện để `SecurityPolicy = None` (không mã hóa chứng chỉ X.509 trên kênh TCP loopback). Trong môi trường mạng nhà máy thực tế cần bật `Basic256Sha256` kèm chứng chỉ số cho Client/Server.

## 3.3. Thiết kế giao diện SCADA/HMI và Phân quyền truy cập (RBAC)

### 1. Hệ thống Đăng nhập, Phân quyền RBAC và Nhật ký kiểm toán (Audit Log)
* **Xác thực bảo mật:** Mật khẩu không lưu dạng văn bản thuần mà được băm bằng thuật toán **`PBKDF2-HMAC-SHA256`** với salt riêng và **`100.000` vòng lặp** (theo khuyến nghị OWASP / NIST SP 800-132), so sánh bằng hàm hằng thời gian `hmac.compare_digest`.
* **Phân quyền 2 vai trò:**
  * **`viewer` (Chỉ xem — Read-Only):** Theo dõi toàn bộ thông số thời gian thực, trạng thái máy cắt, khối dự báo AI, 4 đồ thị xu hướng và tải file CSV. Toàn bộ bảng điều khiển bị ẩn trên UI và bị chặn tại lớp hàm gửi lệnh (*Backend RBAC Guard*).
  * **`admin` (Kỹ sư vận hành):** Toàn quyền đóng/cắt **Hòa lưới (`Grid Breaker`)** và **Pin DC (`Battery Breaker`)**, chỉnh **Tốc độ mô phỏng (`1x / 10x / 30x / 120x`)**, thay đổi chế độ `AUTO / AI-AUTO / MANUAL`, chỉnh ngưỡng cắt đỉnh & TOU, kích hoạt 6 kịch bản QA, bật HVAC, Reset Trip và xem Tab **Nhật ký vận hành (Audit Log)**.
* **Audit Log:** Mọi thao tác đăng nhập, đăng xuất và điều khiển của `admin` được tự động ghi nhận kèm dấu thời gian vào file `scada_audit_log.csv`.

### 2. Kỹ thuật tối ưu hiển thị thời gian thực
Để giữ nhịp cập nhật mượt mà `1 giây/lần` mà không gây giật giao diện, phía SCADA Client sử dụng `asyncio.gather` phân giải song song danh sách node kết hợp hàm đọc lô bất đồng bộ **`await client.read_values(read_nodes)`** (thay vì 30+ lượt đọc tuần tự từng tag), đồng thời bọc khu vực hiển thị trong **`@st.fragment(run_every=1.0)`** của Streamlit để chỉ làm mới vùng số liệu và 4 đồ thị Plotly mà không tải lại thanh điều khiển Sidebar.

## 3.4. Mở rộng nâng cao: Dữ liệu và Huấn luyện lớp AI hỗ trợ giám sát
* **Bộ dữ liệu 30 ngày (`21.600` mẫu, chu kỳ 2 phút, `seed = 42`):** Bao gồm vận hành bình thường qua 4 chế độ thời tiết (có 2 ngày mưa dầm `13/06` và `26/06`) xen kẽ các đợt sự cố không chồng lấn thuộc 5 kịch bản. Phân bố nhãn thực tế: `Alarm_Code 0`: **21.419** (`99.16%`), `1`: **26** (`0.12%`), `2`: **36** (`0.17%`), `3`: **53** (`0.25%`), `4`: **66** (`0.31%`).
* **Kỹ thuật đặc trưng (19 đặc trưng vật lý & chuỗi thời gian):** Ngoài 10 tín hiệu đo tức thời, hệ thống tạo thêm mã hóa vòng tròn thời gian ($\sin/\cos$ giờ trong ngày), tốc độ tăng nhiệt $\Delta T/\Delta t$, tốc độ sụt áp $\Delta V_{\text{DC}}/\Delta t$, giá trị trễ 10 phút (`lag5`), trung bình trượt 30 phút (`roll15`) và nội trở ước lượng trực tuyến $R_{\text{est}} = |720 - V_{\text{DC}}| / \max(|I_{\text{DC}}|, 10)$. Đặc biệt, $\Delta T/\Delta t$ và $\Delta V_{\text{DC}}/\Delta t$ được **chuẩn hóa theo tỷ lệ `120 / dt_sec`** khi chạy trực tuyến giúp AI giữ nguyên độ chính xác ở mọi tốc độ demo (`1x / 10x / 30x / 120x`).
* **Chống rò rỉ dữ liệu & Xử lý mất cân bằng lớp:** Chia tập **theo đúng trình tự thời gian** (24 ngày đầu `17.268` mẫu Train / 6 ngày cuối `4.317` mẫu Test — tuyệt đối không trộn ngẫu nhiên). Nhãn cảnh báo sớm `16 phút` (`8 bước`) được huấn luyện bằng `RandomForestClassifier` với `class_weight='balanced_subsample'`; mô hình dự báo `+30 phút` (`15 bước`) cho `P_Load` và `P_PV` sử dụng `HistGradientBoostingRegressor`.

## 3.5. Kiến trúc An toàn 3 Lớp (Defense-in-Depth) và Cơ chế Fallback

| Lớp bảo vệ | Chủ thể | Phạm vi quyền hạn & Cơ chế hoạt động |
| :--- | :--- | :--- |
| **Lớp 1 — Bảo vệ cứng (Hard Safety)** | Bộ điều khiển bảo vệ (`BESSController`) | **Quyền tối thượng:** tự động Interlock, Hold-off, Lockout 3 lần và Latched Trip tức thời khi chạm ngưỡng vật lý (`55°C`, `600 V`, `850 V`), vượt quyền cả AI lẫn Admin. |
| **Lớp 2 — Hỗ trợ & Phòng ngừa sớm (AI)** | `BESSAIEngine` (chế độ `AI-AUTO`) | • `40% – 70%`: **ADVISORY** (cảnh báo sớm 16 phút trên SCADA).<br>• `70% – 90%`: **PRE_DERATING** (giảm tải mềm còn `65%`).<br>• `>= 90%` **KÈM Cơ chế xác nhận điều kiện điện–nhiệt mô phỏng (*Simulated Physical-Condition Guard*:** $T \ge 48^\circ\text{C} \land \Delta T \ge 0.8^\circ\text{C}/2\text{p}$, hoặc $V_{\text{DC}} \le 615\text{ V} / \ge 835\text{ V}$): kích hoạt **PREVENTIVE_SHUTDOWN** chốt cứng.<br>• Tối ưu thích nghi `TOU_Target_SOC` (`55%` ngày nắng / `70%` mây / `85%` mưa dầm). |
| **Lớp 3 — Giám sát & Khôi phục** | Kỹ sư vận hành (`admin`) | Nắm quyền duy nhất **Reset Trip / Lockout**, đóng lại Pin DC / Hòa lưới và bật/tắt chế độ `AI-AUTO`. AI tuyệt đối không tự đóng điện trở lại sau khi đã cắt. |

* **Cơ chế Fallback an toàn:** Nếu thư mục model AI bị thiếu, file `.joblib` lỗi hoặc suy luận phát sinh ngoại lệ/giá trị không hợp lệ, `BESSAIEngine` tự trả về `ai_ready = False`, `derate_factor = 1.0`, `preventive_shutdown = False`, và hệ thống tự động hồi về chế độ **`AUTO`** thuần túy với toàn bộ Lớp 1 bảo vệ cứng vẫn hoạt động nguyên vẹn.

---

# CHƯƠNG 4: KẾT QUẢ MÔ PHỎNG, KIỂM CHỨNG VÀ ĐÁNH GIÁ HỆ THỐNG

## 4.1. Thiết lập môi trường thực nghiệm
Toàn bộ thực nghiệm được thực hiện trên hệ điều hành Windows với Python 3.13 (môi trường ảo `.venv`: `numpy`, `pandas`, `asyncua 2.1.0`, `streamlit 1.67.0`, `plotly`, `matplotlib`, `scikit-learn 1.10.0`, `joblib 1.6.0`). Các kịch bản V&V chạy ở chế độ tất định (`deterministic = True`); bộ dữ liệu 30 ngày và quá trình huấn luyện AI cố định `seed = 42` đảm bảo khả năng tái lập kết quả 100%.

## 4.2. Kiểm chứng toán học (Verification) và Đối chiếu đặc tính (Validation)
Cần phân biệt rõ hai khái niệm trong đánh giá mô hình mô phỏng:
* **Verification (Kiểm chứng cài đặt toán học):** Xác minh mã nguồn giải đúng các phương trình vật lý đã thiết lập. Kết quả chạy chu kỳ chuẩn `22 giờ` (`06:00 → 04:00`, `SOC₀ = 45%`):
  * Sai số cân bằng công suất nút PCC tối đa: **`2.84e-14 kW`** — đây là sai số làm tròn dấu phẩy động `float64` (về mặt toán học bằng `0`), khẳng định bảo toàn công suất tuyệt đối tại PCC.
  * Sai số đếm Coulomb SOC tối đa: **`8.86e-08 %`** — khẳng định tích phân Coulomb nhất quán hoàn toàn.
* **Validation (Đối chiếu đặc tính chuẩn):** Xác minh đáp ứng động học phù hợp tiêu chuẩn vận hành BESS thực tế: công suất lưới trung bình giờ cao điểm (`17:30 – 21:30`) giữ phẳng đúng **`120.00 kW`**, SOC giảm tải mềm mượt từ `15% → 10.01%` rồi kích hoạt Hard Interlock; khi phụ tải quá tải `500 kW` kèm sụt áp lưới `0.85 p.u.`, PCS kẹp chuẩn xác `P = 200.00 kW`, `Q = 150.00 kVAr`, `S = 250.00 kVA`.

![Kiểm chứng vận hành chuẩn 22 giờ](images/fig_24h_normal_operation.png)
*Hình 4.1: Phối hợp công suất PV – Load – BESS – Grid cắt đỉnh `120 kW` và đáp ứng SOC giảm tải mềm (`15% → 10%`).*

---

## 4.3. Kết quả vận hành dài hạn và Kiểm thử tự động giới hạn vận hành

### 1. Phân tích vận hành 3 ngày và 30 ngày
Trên chuỗi thời gian 3 ngày (`Hình 4.2`), đường cong Solar PV chuyển tiếp mượt mà nhờ bộ lọc mây bậc 1; khung giờ sạc TOU (`00:00 – 05:00`) sạc đều `-85 kW` tới `75%` rồi giữ phẳng `STANDBY (0 kW)`, không còn hiện tượng chattering. Đợt sự cố sụt áp DC lúc `10:40 – 11:20` ngày `02/06` thể hiện rõ 3 nhịp bảo vệ có trễ Hold-off `12 phút` trước khi chuyển trạng thái bảo vệ.

![Diễn biến chi tiết 3 ngày vận hành](images/plot_1_timeseries_3days.png)
*Hình 4.2: Diễn biến chi tiết 3 ngày vận hành (chu kỳ 2 phút) — Công suất, SOC/V_DC và Dòng điện/Nhiệt độ.*

Trên toàn cảnh 30 ngày (`Hình 4.3` và `Hình 4.4`), hệ thống thể hiện đầy đủ dải vận hành `SOC 10% – 90%`, sản lượng sạc/xả đạt `~250 – 500 kWh/ngày`, suy hao `SOH` giảm mượt từ `100.00% → 99.86%` (`~1.7%/năm`, phù hợp tuổi thọ pin LFP). Đặc biệt, hai **ngày mưa dầm (`13/06`: PV đỉnh `41.0 kW`; `26/06`: PV đỉnh `43.6 kW`)** cho thấy nền nhiệt mát hơn và vai trò thiết yếu của sạc TOU ban đêm giúp BESS vẫn đủ năng lượng cắt đỉnh buổi tối khi không có nắng trưa.

![Báo cáo vận hành đầy đủ 1 tháng](images/plot_1month_full.png)
*Hình 4.3: Báo cáo vận hành hệ thống BESS trong 1 tháng (30 ngày – 21.600 mẫu) gồm 4 biểu đồ đồng bộ.*

![Phân tích khám phá dữ liệu EDA](images/plot_3_eda_distributions.png)
*Hình 4.4: Phân bố đặc trưng (Histograms) và Ma trận tương quan Pearson trên tập dữ liệu 30 ngày.*

### 2. Kết quả kiểm thử tự động (13/13 Test Case PASS)
Chạy lệnh `python -m unittest -v test_bess_qa.py` đạt **`13/13 PASS`** trong `3.06 giây`, xác nhận đồng thời cả 6 kịch bản QA, cơ chế DC Auto-reclosing Lockout sau 3 lần, TOU chống chattering, kiểm chứng V&V, đóng/cắt máy cắt Hòa lưới & Pin DC, xác thực RBAC + Audit Log và bộ máy AI 3 lớp (chi tiết ma trận test tại Phụ lục B).

---

## 4.4. Kết quả đánh giá lớp mở rộng AI trên tập Test (6 ngày cuối)

Đánh giá trên tập kiểm thử độc lập gồm **`4.317` mẫu** (6 ngày cuối cùng, tách hoàn toàn theo thời gian khỏi 24 ngày huấn luyện):

| Mô hình AI | Chỉ số đánh giá trên tập Test (`4.317` mẫu) | Nhận xét kỹ thuật |
| :--- | :--- | :--- |
| **Cảnh báo sớm `16 phút`** (`support = 22` mẫu dương) | `ROC-AUC = 0.9597` \| `Recall = 90.91%` (`20/22`) \| `Precision = 54.05%` \| `F1 = 0.6780` \| **`False Alarm Rate = 0.40%`** (`17/4.295`) | Bắt trúng `20/22` mẫu sự cố sớm tới 16 phút; tỷ lệ báo nhầm rất thấp (`0.40%`), phù hợp kết hợp Khóa xác nhận mô phỏng chống cắt oan. |
| **Phân loại `Alarm_Code 0–4`** | **`Macro F1-Score = 0.9629`** | Phân biệt chính xác 5 trạng thái vận hành & sự cố. |
| **Dự báo Solar PV (`+30 phút`)** | `MAE = 6.01 kW` \| `RMSE = 14.67 kW` \| **`R² = 0.9269`** | Bám sát đường cong bức xạ kể cả ngày mây và ngày mưa dầm `26/06`. |
| **Dự báo Phụ tải (`+30 phút`)** | `MAE = 15.70 kW` \| `RMSE = 31.51 kW` \| `R² = 0.3376` | Bám tốt xu hướng tải nền; `RMSE` tăng và `R²` thấp chủ yếu do tập Test chứa xung sự cố quá tải đột biến (`310–500 kW`) không thể đoán trước 30 phút. |

![Đánh giá mô hình AI cảnh báo sớm](images/plot_ai_1_fault_evaluation.png)
*Hình 4.5: Confusion Matrix, đường cong ROC (`AUC = 0.9597`) và Top 10 đặc trưng quan trọng nhất của mô hình cảnh báo sớm 16 phút.*

![Đánh giá mô hình AI dự báo 30 phút](images/plot_ai_2_forecast_30min.png)
*Hình 4.6: So sánh Dự báo 30 phút của AI với Thực tế cho Phụ tải `P_Load` và Solar PV trên 2 ngày mẫu thuộc tập Test.*

---

## 4.5. Đánh giá hiệu năng thời gian thực, độ trễ và vận hành SCADA

### 1. Bảng đo thực nghiệm độ trễ vòng lặp (`mean / p95`)
Đo trực tiếp trên máy thực nghiệm qua 40 chu kỳ mô phỏng + AI inference ở từng tốc độ và 15 phiên đọc lô `asyncua` (34 Tag) qua loopback `127.0.0.1`:

| Chế độ tốc độ | Thời gian mô phỏng vật lý (`mean`) | Thời gian suy luận 3 model AI (`mean`) | Tổng Server + AI (`mean` / `p95`) | Đọc lô `asyncua` 34 Tag (`mean` / `p95`) | Hành vi vòng lặp & Đánh giá KPI `1.0 s` |
| :---: | :---: | :---: | :---: | :---: | :--- |
| **`1x` (`1s = 1s`)** | `0.197 ms` | `109.79 ms` | `109.99 / 123.62 ms` | `16.64 / 20.51 ms` | **Đạt KPI** (`~127 ms << 1000 ms`), không trễ nhịp |
| **`10x` (`1s = 10s`)** | `0.150 ms` | `107.50 ms` | `107.65 / 119.03 ms` | `16.64 / 20.51 ms` | **Đạt KPI** (`~124 ms << 1000 ms`), tối ưu demo AI |
| **`30x` (`1s = 30s`)** | `0.156 ms` | `117.86 ms` | `118.02 / 144.73 ms` | `16.64 / 20.51 ms` | **Đạt KPI**, giữ nguyên 1 bước/giây, gom 5 dòng/lần ghi CSV |
| **`120x` (`1s = 2p`)** | `0.154 ms` | `111.92 ms` | `112.07 / 132.35 ms` | `16.64 / 20.51 ms` | **Đạt KPI**, không bỏ nhịp vật lý (`LOG_BUFFER_SIZE = 5`) |

* **Độ tin cậy khi mất kết nối:** Khi tạm dừng `opcua_server.py`, giao diện SCADA bắt ngoại lệ timeout sau `3.0 s`, hiển thị cảnh báo trực quan mà không sập ứng dụng, và tự khôi phục luồng hiển thị ngay ở chu kỳ `@st.fragment` kế tiếp khi Server khởi động lại.

### 2. Trình diễn vận hành trên SCADA (Slow-Motion `10x`: `AUTO` vs `AI-AUTO`)
Khi chuyển tốc độ sang `10x (1s = 10s)` và kích hoạt **Kịch bản 3 (Quá nhiệt > 55°C)**:
* Ở chế độ **`AUTO`**: nhiệt độ tăng dần từ `52.5°C` qua hơn `15 giây` thực tế trước khi chạm `55°C`; ngay từ giây thứ 1–2, khối AI đã cảnh báo xác suất `84.9% → 90.6%` giúp kỹ sư đủ thời gian bấm **Bật HVAC** hoặc **Cắt Pin DC** thủ công.
* Ở chế độ **`AI-AUTO`**: giây thứ 1 (`52.77°C`), AI tự kích hoạt giảm tải mềm `PRE_DERATING`; giây thứ 2 (`53.01°C`), khi xác suất đạt `90.6%` kèm xác nhận điều kiện điện–nhiệt mô phỏng, hệ thống kích hoạt **`PREVENTIVE_SHUTDOWN`** ngắt phòng ngừa sớm trước khi chạm ngưỡng Trip cứng `55°C` và yêu cầu tài khoản `admin` làm mát, bấm Reset (lưu vết đầy đủ trong Tab Audit Log).

---

# KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN

## 1. Bảng đối chiếu Mục tiêu đề tài T10 – Kết quả – Minh chứng

| Yêu cầu đề tài T10 | Kết quả đạt được | Minh chứng |
| :--- | :--- | :--- |
| Xây mô hình BESS (`SOC`, `SOH`, `P/Q`, `PCS`, `Meter`, giới hạn vận hành) | Hoàn thành mô hình OCV–$R_{\text{int}}$, PCS `250 kVA`, Meter PCC, 4 chế độ thời tiết (có mưa dầm) | Chương 2; Hình 4.1 (`err = 2.84e-14 kW`); `13/13` test PASS |
| Xây logic điều khiển `P/Q–SOC` & mở rộng `Peak Shaving` / hỗ trợ lưới | Hoàn thành `AUTO/MANUAL`, cắt đỉnh `120 kW`, TOU Hysteresis `2%`, Volt-VAr Droop, Lockout 3 lần | Hình 4.1, 4.2, 4.3; `test_bess_qa.py` |
| Truyền thông `OPC UA` & giao diện `SCADA Dashboard` | OPC UA Server (`asyncua`, 36 Tag), SCADA đọc lô `read_values` (`16.6 ms`), RBAC + Audit Log | Chương 3; Bảng đo độ trễ Mục 4.5; Phụ lục A & B |
| Mở rộng nâng cao (Lớp AI hỗ trợ giám sát & phòng ngừa) | 3 mô hình AI (`ROC-AUC = 0.9597`, `PV R² = 0.9269`), kiến trúc An toàn 3 lớp + Slow-Motion `10x` | Hình 4.5, 4.6; `models/ai_metrics.json` |

## 2. Hạn chế của đồ án
1. Mô hình pin gộp mức Pack (chưa mô phỏng sai lệch cân bằng cell và nhánh RC động lực học quá độ).
2. Kênh OPC UA cục bộ chưa bật mã hóa chứng chỉ X.509 (`SecurityPolicy = None`).
3. Thuật toán EMS là dạng quy tắc (*Rule-based*), chưa tích hợp bài toán tối ưu toán học MILP theo biểu giá điện động.

## 3. Hướng phát triển
* Bổ sung mô-đun phân tích kinh tế theo biểu giá 3 khung giờ của EVN (so sánh chi phí Có BESS vs Không BESS trong 1 năm và thời gian hoàn vốn).
* Mở rộng chức năng hỗ trợ tần số (*Frequency Support P–f*) cho chế độ Microgrid độc lập.
* Triển khai thử nghiệm *Hardware-in-the-Loop (HIL)* kết nối OPC UA Server với bộ điều khiển PLC công nghiệp thực tế (Siemens S7-1200/1500) có bật bảo mật chứng chỉ X.509.

---

# TÀI LIỆU THAM KHẢO

1. **IEEE Std 1547-2018**, *IEEE Standard for Interconnection and Interoperability of Distributed Energy Resources with Associated Electric Power Systems Interfaces*, IEEE, 2018.
2. **IEC 62933-5-2**, *Electrical Energy Storage (EES) Systems — Safety Requirements for Grid-Integrated EES Systems*, IEC, 2020.
3. **UL 9540A / NFPA 855**, *Standard for the Installation of Stationary Energy Storage Systems*, NFPA, 2023.
4. **IEC 61508**, *Functional Safety of Electrical/Electronic/Programmable Electronic Safety-Related Systems*, IEC, 2010.
5. **IEC 62541**, *OPC Unified Architecture (OPC UA) Specification*, OPC Foundation.
6. **Bộ Công Thương Việt Nam**, *Thông tư số 39/2015/TT-BCT quy định hệ thống điện phân phối*, 2015.
7. **G. L. Plett**, *Battery Management Systems, Volume I: Battery Modeling* (Equivalent Circuit OCV–Rint Models), Artech House, 2015.
8. **OWASP Foundation**, *Password Storage Cheat Sheet (PBKDF2-HMAC-SHA256)*, 2024.
9. **FreeOpcUa Project**, *`opcua-asyncio` (`asyncua`) Documentation*, https://github.com/FreeOpcUa/opcua-asyncio.

---

# PHỤ LỤC

## Phụ lục A: Lược đồ Tag OPC UA (`BESS_Station`, Namespace `http://bess.simulation.vn`)

| Nhóm | Tên Tag (`BrowseName`) | Kiểu dữ liệu | Quyền | Đơn vị / Ý nghĩa |
| :--- | :--- | :---: | :---: | :--- |
| **Đo lường Pin & PCS** | `Sim_Time`, `PCS_Status` | `String` | `R` | Thời gian mô phỏng; trạng thái (`STANDBY/CHARGING/DISCHARGING/ISOLATED/FAULT`) |
| **Đo lường Pin & PCS** | `SOC`, `SOH`, `V_DC`, `I_DC`, `Temp` | `Double` | `R` | `%`, `%`, `V`, `A`, `°C` |
| **Đo lường Pin & PCS** | `P_AC_kW`, `Q_AC_kVAr`, `S_kVA` | `Double` | `R` | `kW`, `kVAr`, `kVA` |
| **Đo lường PCC Meter** | `P_PV_kW`, `P_Load_kW`, `P_Grid_kW`, `Grid_V_pu` | `Double` | `R` | `kW`, `kW`, `kW`, `p.u.` |
| **Cảnh báo & Bảo vệ** | `Alarm_Message`, `Alarm_Code`, `Interlock_Charge`, `Interlock_Discharge` | `Str/Int/Bool` | `R` | Mã lỗi `0–6`, trạng thái khóa liên động |
| **KPI Năng lượng** | `KPI_Energy_Charged_kWh`, `KPI_Energy_Discharged_kWh`, `KPI_RoundTrip_Eff` | `Double` | `R` | `kWh`, `kWh`, `%` (Hiệu suất chu kỳ RTE) |
| **Lớp AI mở rộng** | `AI_Pred_Load_kW`, `AI_Pred_PV_kW`, `AI_Fault_Prob_Pct`, `AI_Action`, `AI_Advisory_Msg` | `Double/Str` | `R` | Dự báo `+30p`, xác suất lỗi `16p`, cấp độ tác động |
| **Điều khiển Admin** | `Ctrl_Mode`, `Ctrl_P_Setpoint_kW`, `Ctrl_Q_Setpoint_kVAr` | `Str/Double` | `R/W` | `AUTO / AI-AUTO / MANUAL`, điểm đặt P/Q |
| **Điều khiển Admin** | `Ctrl_Grid_Breaker`, `Ctrl_Battery_Breaker` | `Boolean` | `R/W` | Đóng/Cắt Hòa lưới & Contactor Pin DC |
| **Điều khiển Admin** | `Ctrl_Peak_Threshold_kW`, `Ctrl_TOU_Target_SOC`, `Ctrl_Sim_Dt_Sec` | `Double` | `R/W` | Ngưỡng cắt đỉnh, mục tiêu TOU, tốc độ (`1–120 s`) |
| **Kịch bản & Bảo trì** | `Sim_Scenario`, `Trigger_Scenario_Init`, `Ctrl_Reset_Trip`, `Ctrl_Repair_Cooling` | `Str/Bool` | `R/W` | Nạp 6 kịch bản QA, giải trừ Trip, bật HVAC |

## Phụ lục B: Lược đồ Audit Log và Ma trận 13 Test Case tự động
* **Lược đồ `scada_audit_log.csv`:** `Timestamp | Username | Role | Action | Details` (ghi nhận `LOGIN`, `LOGOUT`, `GRID_BREAKER`, `BATTERY_BREAKER`, `SIM_SPEED`, `UPDATE_PARAMS`, `TRIGGER_SCENARIO`, `RESET_TRIP`, `REPAIR_HVAC`).
* **Ma trận 13 Test Case (`test_bess_qa.py` — Kết quả: `13/13 PASS`):**
  1. `test_scenario_1_deep_discharge` — Kiểm tra Interlock xả khi `SOC = 5%`.
  2. `test_scenario_2_dc_undervoltage_and_holdoff` — Sụt áp `V_DC < 600 V` tại `SOC = 15%`, Fast Ramp-Down & Hold-off.
  3. `test_scenario_3_thermal_runaway_latch_and_reset` — Soft Derating → Latched Trip `> 55°C` → từ chối Reset `>= 50°C` → HVAC & Reset thành công.
  4. `test_scenario_4_overload_grid_sag_p_priority` — Kẹp chuẩn `200 kW / 150 kVAr / 250 kVA`.
  5. `test_scenario_5_dc_overvoltage_before_soc_max` — Quá áp `V_DC > 850 V` trước khi SOC chạm `90%`.
  6. `test_scenario_6_cloud_transient_ramp_rate` — Đảo chiều `-150 → -30 → +90 → +165 kW` đúng `60 kW/phút`.
  7. `test_dc_auto_reclosing_lockout_after_3_attempts` — Lockout sau 3 lần đóng lại thất bại + Reclaim Time + Reset.
  8. `test_tou_offpeak_charging_no_chattering` — Sạc TOU `00:00–05:00` phẳng, không xả ngược.
  9. `test_vv_math_conservation_and_peak_shaving` — Sai số cân bằng `< 1e-9 kW`, Coulomb `< 1e-5%`, cắt đỉnh `120 kW`.
  10. `test_battery_breaker_open_isolates_battery` — Cắt Pin DC ép `P = 0, I_DC = 0, status = ISOLATED`.
  11. `test_grid_breaker_open_islanded_mode` — Cắt Hòa lưới ép `P_Grid = 0`, BESS gánh tải độc lập.
  12. `test_scada_auth_rbac_and_audit_log` — Xác thực `admin`/`viewer`, từ chối sai mật khẩu, ghi/đọc Audit Log.
  13. `test_ai_engine_inference_and_3_layer_safety_guard` — Nạp model AI, suy luận bình thường không cắt oan, AI Preventive Shutdown + Admin Reset.

## Phụ lục C: Hướng dẫn cài đặt và vận hành nhanh
```powershell
# 1. Cài đặt thư viện
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Chạy bộ kiểm thử tự động (13/13 PASS)
.\.venv\Scripts\python.exe -m unittest -v test_bess_qa.py

# 3. Khởi động hệ thống (mở 2 cửa sổ Terminal)
# Terminal 1 - OPC UA Server:
.\.venv\Scripts\python.exe opcua_server.py
# Terminal 2 - Giao diện SCADA HMI:
.\.venv\Scripts\streamlit.exe run scada_dashboard.py
```
* **Tài khoản demo:** `admin` / `admin123` (toàn quyền) và `viewer` / `viewer123` (chỉ xem).
