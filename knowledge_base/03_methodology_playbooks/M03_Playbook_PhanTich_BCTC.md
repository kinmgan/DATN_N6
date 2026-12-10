---
doc_id: M03_Playbook_PhanTich_BCTC
title: "Playbook Phân tích Báo cáo Tài chính & Đối chiếu Thuế / Sao kê"
authority_level: METHODOLOGY
pillar:
  - FINANCIAL
stages:
  - S6
effective_date: "2026-01-01"
status: EFFECTIVE
related_docs:
  - P01_DemoBank_Credit_Policy
  - R01_VAS_TT200_Key_Accounts
  - R02_Banking_Glossary_and_Source_Semantics
---

# M03 — Playbook Phân tích BCTC & Đối chiếu Thuế / Sao kê (S6)

> **Lưu ý thẩm quyền (`METHODOLOGY`):** Tài liệu này chuẩn hóa quy trình vệ sinh dữ liệu, công thức tính chỉ số tài chính, kỹ thuật đối chiếu chéo Thuế – Sao kê và bộ dấu hiệu bất thường (`Red Flags`). Ngưỡng đánh giá theo ngành tham chiếu trực tiếp tại `P01_DemoBank_Credit_Policy` (§5); ý nghĩa tài khoản kế toán tra cứu tại `R01_VAS_TT200_Key_Accounts`.

---

## 1. Bước kiểm tra vệ sinh dữ liệu BCTC trước khi tính toán

Trước khi đưa bất kỳ con số nào vào công thức ở giai đoạn `S6`, Analyst / Agent bắt buộc thực hiện **6 phép kiểm vệ sinh dữ liệu đầu vào (`Data Hygiene Check`)** trên bộ hồ sơ `F01`:

1. **Đúng chủ thể & phạm vi hợp nhất:**
   - Kiểm tra tên pháp nhân và MST trên bìa/đầu bảng BCTC khớp với bên vay trên `A01`/`L01`.
   - Tách bạch **BCTC riêng lẻ của bên vay** với **BCTC hợp nhất** (`P01 §5.1`). Mọi chỉ tiêu đánh giá khả năng trả nợ trực tiếp của bên vay phải tính trên BCTC riêng lẻ; nếu bên vay là công ty mẹ có BCTC hợp nhất thì phân tích song song cả hai để phát hiện đòn bẩy hoặc lỗ ẩn ở công ty con, tuyệt đối không trộn số đầu kỳ của bản riêng lẻ với số cuối kỳ của bản hợp nhất.
2. **Đúng kỳ kế toán, mốc thời gian & tính liên tục (hồi tố):**
   - Kiểm tra đủ số năm BCTC tối thiểu theo `P01 · POL-CUS-003` (≥ 2 năm gần nhất; nếu ngày thẩm định cách ngày kết thúc năm tài chính `> 6 tháng` phải có thêm BCTC quý/bán niên gần nhất theo `P01 §0.3`).
   - Đối chiếu cột *"Số cuối năm"* của BCTC năm $N-1$ với cột *"Số đầu năm"* trên BCTC năm $N$. Nếu lệch → kiểm tra Thuyết minh xem doanh nghiệp có điều chỉnh hồi tố hợp lệ hay nộp hai phiên bản BCTC khác nhau.
3. **Đúng đơn vị tiền tệ & dấu âm/dương khi OCR:**
   - Xác nhận đơn vị trên từng biểu mẫu (`VND`, `nghìn VND`, `triệu VND`, `tỷ VND`) trước khi chuẩn hóa về cùng một đơn vị tính.
   - Kiểm tra lỗi OCR phổ biến trên BCTC Việt Nam: số trong ngoặc đơn `(1.250)` trên KQKD/LCTT hoặc dự phòng (`TK 229`), hao mòn lũy kế (`TK 214`), lỗ lũy kế (`TK 421` âm) là **số âm**, không được đọc thành số dương.
4. **Kiểm tra yêu cầu kiểm toán & ý kiến kiểm toán:**
   - Đối chiếu quy mô khoản vay với điều kiện bắt buộc kiểm toán tại `P01 · POL-CUS-003` (khoản vay `≥ 50 tỷ đồng` yêu cầu BCTC năm gần nhất đã kiểm toán).
   - Đọc toàn văn Báo cáo kiểm toán độc lập: phân loại rõ *Chấp nhận toàn phần*, *Chấp nhận toàn phần có đoạn nhấn mạnh*, *Ngoại trừ*, *Trái ngược* hay *Từ chối đưa ra ý kiến* để áp dụng `P01 · POL-FIN-006` (Ngoại trừ → SOFT bắt buộc lượng hóa ảnh hưởng; Trái ngược/Từ chối → HARD).
5. **Kiểm tra 4 đẳng thức cân đối kế toán cơ bản:**
   - $\text{Tổng Tài sản (Mã 270)} = \text{Tổng Nguồn vốn (Mã 440)} = \text{Nợ phải trả (Mã 300)} + \text{Vốn chủ sở hữu (Mã 400)}$.
   - $\text{Tiền và tương đương tiền cuối kỳ trên LCTT (Mã 70)} = \text{Mã 110 trên BCĐKT}$.
   - Biến động $\text{LNST chưa phân phối (TK 421)}$ khớp với $\text{LNST trên KQKD}$ trừ đi trích lập quỹ/chia cổ tức trong Thuyết minh VCSH.
   - Số tổng `TK 131`, `152–156`, `331`, `341` trên BCĐKT khớp với số tổng trên Thuyết minh BCTC và Sổ chi tiết `F03`. Nếu file mờ/cụt cột không khôi phục được cân đối → gán `SOURCE_UNFIT` (`P01 · POL-DOC-005`).
6. **Quy ước số dư bình quân khi tính tỷ số vòng quay / hiệu suất:**
   - Khi ghép một chỉ tiêu thời kỳ (Doanh thu, Giá vốn, LNST) với một chỉ tiêu thời điểm (TSNH, Phải thu, Tồn kho, Phải trả, Tổng tài sản, VCSH), sử dụng **số dư bình quân**: $\bar{X}_N = \frac{X_{\text{đầu năm } N} + X_{\text{cuối năm } N}}{2}$. Nếu kỳ phân tích là BCTC bán niên/quý $k$ tháng thì quy đổi số ngày theo số ngày thực tế của kỳ (ví dụ 180 hoặc 90 ngày) thay vì 365 ngày.

---

## 2. Bộ công thức phân tích tài chính chuẩn

> Các công thức có đánh dấu `(*)` là công thức chuẩn hóa trực tiếp theo định nghĩa tại `P01 §5.1` để so khớp với bảng ngưỡng ngành tại `P01 §5.2`.

### 2.1. Nhóm chỉ tiêu Thanh khoản (Liquidity)

| Chỉ tiêu | Công thức tính | Nguồn / Mã TK (`R01`) | Ý nghĩa thẩm định tín dụng |
|---|---|---|---|
| **Current Ratio** `(*)` *(Hệ số thanh toán hiện hành)* | $\dfrac{\text{Tài sản ngắn hạn}}{\text{Nợ ngắn hạn}}$ | BCĐKT: `Mã 100 ÷ Mã 310` | Đo khả năng dùng tài sản ngắn hạn trang trải nợ ngắn hạn. Nếu cao nhưng chủ yếu nằm ở phải thu khó đòi/tồn kho ứ đọng thì thanh khoản thực vẫn yếu. |
| **Quick Ratio** `(*)` *(Hệ số thanh toán nhanh)* | $\dfrac{\text{Tài sản ngắn hạn} - \text{Hàng tồn kho}}{\text{Nợ ngắn hạn}}$ | BCĐKT: `(Mã 100 − Mã 140) ÷ Mã 310` | Loại trừ hàng tồn kho (tài sản kém thanh khoản nhất trong TSNH). Cần kiểm tra tiếp chất lượng khoản phải thu còn lại. |
| **Cash Ratio** *(Hệ số thanh toán tức thời)* | $\dfrac{\text{Tiền \& TĐ tiền} + \text{Đầu tư TC ngắn hạn dễ thanh khoản}}{\text{Nợ ngắn hạn}}$ | `TK 111, 112, 128` (tiền gửi có kỳ hạn không bị phong tỏa) `÷ Mã 310` | Đệm thanh khoản tức thời để trả nợ đến hạn. Lưu ý loại trừ tiền gửi đang bị phong tỏa làm TSBĐ và kiểm tra tiền mặt `TK 111` ảo. |
| **Net Working Capital — NWC** *(Vốn lưu động ròng)* | $\text{Tài sản ngắn hạn} - \text{Nợ ngắn hạn}$ *(hoặc $\text{VCSH} + \text{Nợ dài hạn} - \text{Tài sản dài hạn}$)* | BCĐKT: `Mã 100 − Mã 310` | Nếu `NWC < 0`: doanh nghiệp đang dùng nguồn vốn ngắn hạn tài trợ cho tài sản dài hạn → kích hoạt cảnh báo lệch kỳ hạn `P01 · POL-FIN-007`. |

### 2.2. Nhóm chỉ tiêu Đòn bẩy & Cấu trúc vốn (Leverage & Solvency)

| Chỉ tiêu | Công thức tính | Nguồn / Mã TK (`R01`) | Ý nghĩa thẩm định tín dụng |
|---|---|---|---|
| **D/E** `(*)` *(Nợ phải trả / VCSH)* | $\dfrac{\text{Tổng Nợ phải trả}}{\text{Vốn chủ sở hữu}}$ | BCĐKT: `Mã 300 ÷ Mã 400` | Mức độ đòn bẩy tổng thể. Trước khi tính, kiểm tra `VCSH > 0` (`P01 · POL-CUS-004` — KO) và loại diện tích vốn tăng ảo chưa góp (`POL-LEG-006`). |
| **Financial Debt / Equity** *(Nợ vay chịu lãi / VCSH)* | $\dfrac{\text{Vay ngắn hạn} + \text{Vay dài hạn}}{\text{Vốn chủ sở hữu}}$ | `TK 341 (ngắn + dài) ÷ Mã 400` | Tách riêng gánh nặng nợ vay tài chính khỏi nợ chiếm dụng thương mại (`TK 331`, người mua trả trước). Dùng kiểm tra trần tổng dư nợ hệ thống ≤ 3× VCSH (`P01 · POL-LIM-004`). |
| **Debt / Assets** *(Hệ số nợ trên tổng tài sản)* | $\dfrac{\text{Tổng Nợ phải trả}}{\text{Tổng Tài sản}}$ | BCĐKT: `Mã 300 ÷ Mã 270` | Phản ánh tỷ lệ tài sản doanh nghiệp được tài trợ bởi chủ nợ. |
| **EBITDA** `(*)` | $\text{LN trước thuế} + \text{Chi phí lãi vay} + \text{Khấu hao TSCĐ}$ | KQKD (`Mã 50 + Mã 23`) + LCTT/Thuyết minh khấu hao | Dòng thu nhập hoạt động trước lãi vay, thuế và khấu hao. Nếu KQKD có lợi nhuận bất thường lớn từ thanh lý tài sản (`LN khác`), cần tính thêm *Core EBITDA* đã chuẩn hóa. |
| **Debt / EBITDA** `(*)` | $\dfrac{\text{Tổng nợ vay chịu lãi hiện hữu} + \text{Khoản vay mới đề xuất}}{\text{EBITDA}}$ | `TK 341` + Đề xuất mới (sau dedup tái cấp) `÷ EBITDA` | Số năm cần thiết để EBITDA trả hết tổng nợ vay chịu lãi. So trực tiếp với ngưỡng HARD tại `P01 §5.2` (và trừ 0,5 lần nếu thuộc ngành Thận trọng `P01 §7.1`). |

### 2.3. Nhóm chỉ tiêu Hiệu quả hoạt động & Chu kỳ chuyển đổi tiền mặt (Activity & CCC)

| Chỉ tiêu | Công thức tính | Nguồn số liệu | Ý nghĩa thẩm định tín dụng |
|---|---|---|---|
| **DSO** *(Kỳ thu tiền bình quân — ngày)* | $\dfrac{\text{Phải thu ngắn hạn khách hàng bình quân}}{\text{Doanh thu thuần}} \times 365$ | `TK 131` bình quân & KQKD `Mã 10` *(Vòng quay phải thu = `365 ÷ DSO`)* | Số ngày trung bình từ lúc bán hàng đến lúc thu được tiền. `DSO` tăng `> 30 ngày` kích hoạt cảnh báo `P01 · POL-FIN-002`, phải bóc sổ tuổi nợ (`F03`). |
| **DIO** *(Số ngày tồn kho bình quân — ngày)* | $\dfrac{\text{Hàng tồn kho bình quân}}{\text{Giá vốn hàng bán}} \times 365$ | `TK 151–158` (gộp `Mã 140`) bình quân & KQKD `Mã 11` *(Vòng quay tồn kho = `365 ÷ DIO`)* | Số ngày hàng nằm trong kho/sản xuất dở dang. `DIO` tăng `> 30 ngày` (`POL-FIN-002`) → nghi ngờ hàng ứ đọng, lỗi thời hoặc chưa kết chuyển giá vốn. |
| **DPO** *(Kỳ trả tiền bình quân — ngày)* | $\dfrac{\text{Phải trả người bán ngắn hạn bình quân}}{\text{Giá vốn hàng bán}} \times 365$ | `TK 331` (dư Có) bình quân & KQKD `Mã 11` | Khả năng chiếm dụng vốn nhà cung cấp. `DPO` tăng đột biến có thể do doanh nghiệp kiệt thanh khoản, trả chậm nhà cung cấp chứ không phải được ưu đãi tín dụng thương mại. |
| **CCC** *(Chu kỳ chuyển đổi tiền mặt — ngày)* | $\text{DSO} + \text{DIO} - \text{DPO}$ | Tổng hợp từ `DSO`, `DIO`, `DPO` | Số ngày thực tế vốn lưu động bị giam trong chu kỳ kinh doanh cần nguồn vốn tự có và vay ngắn hạn bù đắp. Dùng để kiểm chứng kỳ hạn khế ước giải ngân tại `S7`/`S8` (`P01 · POL-REP-001`). |
| **Vòng quay VLĐ** `(*)` | $\dfrac{\text{Doanh thu thuần}}{\text{Tài sản ngắn hạn bình quân}}$ | KQKD `Mã 10 ÷ BCĐKT Mã 100 bình quân` | Đầu vào trực tiếp để kiểm chứng giả định vòng quay VLĐ kế hoạch khi tính hạn mức tín dụng tại `M04 §2.1` (`P01 · POL-NED-002`). |

### 2.4. Nhóm chỉ tiêu Khả năng sinh lời & Dòng tiền trả nợ (Profitability & Coverage)

| Chỉ tiêu | Công thức tính | Nguồn số liệu | Ý nghĩa thẩm định tín dụng |
|---|---|---|---|
| **Gross Margin** *(Biên lợi nhuận gộp)* | $\dfrac{\text{Lợi nhuận gộp}}{\text{Doanh thu thuần}} = \dfrac{\text{Doanh thu thuần} - \text{Giá vốn}}{\text{Doanh thu thuần}}$ | KQKD: `Mã 20 ÷ Mã 10` | Phản ánh sức mạnh định giá và kiểm soát giá vốn cốt lõi. Biên gộp dao động bất thường giữa các năm cần soi giá chuyển nhượng bên liên quan hoặc hạch toán thiếu giá vốn. |
| **EBITDA Margin** *(Biên EBITDA)* | $\dfrac{\text{EBITDA}}{\text{Doanh thu thuần}}$ | `EBITDA ÷ Mã 10` | Hiệu quả sinh tiền hoạt động trên mỗi đồng doanh thu, loại bỏ khác biệt chính sách khấu hao và cấu trúc nợ. |
| **ROS** `(*)` *(Biên lợi nhuận ròng)* | $\dfrac{\text{Lợi nhuận sau thuế}}{\text{Doanh thu thuần}}$ | KQKD: `Mã 60 ÷ Mã 10` | Kiểm tra ngưỡng `ROS > 0` (`P01 §5.2`) và điều kiện không lỗ 2 năm liên tiếp (`P01 · POL-CUS-005`). |
| **ROA & ROE** | $\text{ROA} = \dfrac{\text{LNST}}{\text{Tổng TS bình quân}}$; $\quad \text{ROE} = \dfrac{\text{LNST}}{\text{VCSH bình quân}}$ | KQKD `Mã 60`, BCĐKT `Mã 270, Mã 400` | Đánh giá hiệu quả sinh lời trên tổng tài sản và vốn chủ. Nếu `ROE` cao chỉ nhờ đòn bẩy `D/E` quá lớn trong khi `ROA` thấp hơn lãi suất vay → rủi ro tài chính cao. |
| **CFO & Tỷ lệ CFO / LNST** `(*)` | $\text{CFO} = \text{Lưu chuyển tiền thuần từ HĐKD}$; $\quad \text{Tỷ lệ} = \dfrac{\text{CFO}}{\text{LNST}}$ | LCTT (`Mã 20`) & KQKD (`Mã 60`) | Thước đo **chất lượng lợi nhuận**. Doanh nghiệp có lãi trên giấy nhưng `CFO < 0` liên tục chứng tỏ tiền bị kẹt ở phải thu/tồn kho (`P01 §5.2`, `POL-FIN-001`). |
| **ICR** `(*)` *(Khả năng thanh toán lãi vay)* | $\dfrac{\text{EBIT}}{\text{Chi phí lãi vay}} = \dfrac{\text{LN trước thuế} + \text{Chi phí lãi vay}}{\text{Chi phí lãi vay}}$ | KQKD: `(Mã 50 + Mã 23) ÷ Mã 23` | Đệm an toàn trả lãi vay từ lợi nhuận hoạt động; đối chiếu ngưỡng HARD (`≥ 2,0` hoặc `≥ 1,8` với Xây lắp theo `P01 §5.2`). |
| **DSCR** `(*)` *(Hệ số khả năng trả nợ)* | $\dfrac{\text{LNST} + \text{Khấu hao} + \text{Chi phí lãi vay}}{\text{Nợ gốc dài hạn đến hạn trả trong kỳ} + \text{Chi phí lãi vay}}$ | KQKD + Thuyết minh khấu hao + Lịch trả gốc nợ dài hạn (`F01`/`F03`/`B03`) | Thước đo cốt lõi cho khoản vay trung dài hạn & dự án. Đối chiếu ngưỡng HARD tại `P01 §5.2` (`≥ 1,20 – 1,25`; dự án bình quân `≥ 1,30`, từng năm sau ân hạn `≥ 1,10`). |

---

## 3. Quy trình đối chiếu BCTC (`F01`) ↔ Tờ khai thuế (`F02`) ↔ Sao kê ngân hàng (`F04`)

Mục tiêu của phép kiểm tam giác `F01 ↔ F02 ↔ F04` là xác thực **doanh thu trên BCTC có thực chất và tạo ra dòng tiền qua ngân hàng hay không**, tránh bẫy "BCTC làm đẹp để vay vốn".

### 3.1. Bước 1 — Đối chiếu Doanh thu BCTC (`F01`) vs Tờ khai thuế GTGT / Quyết toán thuế TNDN (`F02`)
1. Cộng tổng chỉ tiêu *Doanh thu hàng hóa, dịch vụ bán ra* trên 12 tờ khai thuế GTGT tháng (hoặc 4 tờ khai quý) của cùng năm tài chính và đối chiếu với `Doanh thu thuần (Mã 10 trên KQKD)` và `Tờ khai quyết toán thuế TNDN`.
2. Tính tỷ lệ chênh lệch sau khi điều chỉnh các khoản khác biệt thời điểm đã có chứng từ: nếu chênh lệch `> 10%` → kích hoạt cảnh báo `P01 · POL-FIN-004` (SOFT, bắt buộc giải trình).
3. **Phân biệt nguyên nhân chênh lệch:**
   - **Chênh lệch HỢP LỆ (giải thích được bằng chuẩn mực kế toán & thuế):**
     - Khác thời điểm ghi nhận giữa VAS và Luật Thuế GTGT (ví dụ: ngành xây lắp/dịch vụ xuất hóa đơn khi thu tiền tạm ứng theo tiến độ hợp đồng hoặc nghiệm thu từng phần sang đầu tháng 01 năm sau; hàng xuất khẩu làm thủ tục hải quan cuối ngày 31/12).
     - Các khoản giảm trừ doanh thu (chiết khấu thương mại, hàng bán bị trả lại, giảm giá hàng bán) hoặc doanh thu hoạt động tài chính (`TK 515`), thu nhập khác (`TK 711`) không kê khai ở chỉ tiêu hàng hóa chịu thuế GTGT thông thường.
   - **Chênh lệch BẤT THƯỜNG (dấu hiệu rủi ro cao):**
     - Doanh thu trên BCTC nộp ngân hàng **cao vượt trội** so với tờ khai thuế GTGT/TNDN đã nộp cơ quan thuế mà không có biên bản nghiệm thu/hóa đơn đầu năm sau giải thích → nghi ngờ **lập hai bộ BCTC hoặc ghi khống doanh thu chưa xuất hóa đơn** để đẩy quy mô hạn mức vay.
     - Doanh thu tờ khai thuế thay đổi liên tục qua nhiều tờ khai bổ sung ngay sát ngày nộp hồ sơ vay vốn.

### 3.2. Bước 2 — Đối chiếu Doanh thu BCTC (`F01`) vs Doanh số ghi có Sao kê ngân hàng (`F04` & `X02`)
1. **Quy trình làm sạch dòng tiền ghi có (`Clean Credit Turnover`) — Cấm lấy tổng phát sinh Có thô trên sao kê làm doanh thu:**
   $$\text{Doanh số ghi có thuần từ bán hàng} = \text{Tổng phát sinh Có trên sao kê các TCTD} - \text{Các khoản ghi có phi doanh thu}$$
   *Danh mục bắt buộc loại trừ khỏi phát sinh Có:*
   - Tiền giải ngân vốn vay từ DemoBank và các TCTD khác;
   - Chuyển tiền nội bộ giữa các tài khoản thanh toán/tiền gửi của chính doanh nghiệp tại cùng hoặc khác ngân hàng;
   - Tiền thu góp vốn của cổ đông, tiền vay mượn cá nhân/bên liên quan, hoàn ứng nội bộ;
   - Tiền tất toán sổ tiết kiệm gốc quay về tài khoản thanh toán, tiền thu hộ chi hộ đã đối ứng chi ra ngay.
2. **So sánh & giải thích:**
   - Lưu ý: Doanh số thu tiền bán hàng đã bao gồm thuế GTGT đầu ra (thường 8%–10%) và chịu ảnh hưởng bởi biến động phải thu đầu kỳ – cuối kỳ:
     $$\text{Tiền thu bán hàng kỳ vọng (gồm VAT)} \approx \text{Doanh thu thuần} + \text{VAT đầu ra} + \text{Phải thu đầu kỳ} - \text{Phải thu cuối kỳ} + \Delta \text{Khách hàng trả trước}$$
   - Kiểm tra tỷ lệ `Doanh số ghi có thuần qua các TCTD ÷ Doanh thu BCTC`: nếu `< 50%` → kích hoạt cảnh báo `P01 · POL-FIN-005` (SOFT, bắt buộc giải thích).
   - **Dấu hiệu dòng tiền lòng vòng (`Round-tripping`):** Tiền vừa ghi có từ đối tác A trong ngày lập tức chuyển hết sang đối tác B/cá nhân C với số tiền xấp xỉ bằng nhau, lặp đi lặp lại để "quay doanh số tài khoản", số dư cuối ngày luôn gần bằng 0.

---

## 4. Catalog Red Flags BCTC & Lưu ý đặc thù theo ngành

### 4.1. Bảng Red Flags BCTC trọng yếu

| Mã | Dấu hiệu bất thường (Red Flag) | Chỉ tiêu / Tài khoản cần soi sâu | Câu hỏi chất vấn khách hàng & Hành động của Analyst |
|---|---|---|---|
| **RF-FIN-01** | Doanh thu & lợi nhuận tăng mạnh (`> 20%`) nhưng `CFO` âm hoặc sụt giảm sâu (`P01 · POL-FIN-001`) | KQKD, LCTT (`Mã 20`), biến động `TK 131`, `152–156` | *"Vì sao doanh thu tăng nhưng tiền không thu về được? Khách hàng nào đang chiếm dụng vốn lớn nhất?"* — Yêu cầu sổ tuổi nợ `F03` và sao kê thu tiền sau ngày khóa sổ BCTC. |
| **RF-FIN-02** | Phải thu khách hàng hoặc Tồn kho tăng nhanh vượt tốc độ tăng doanh thu; `DSO` / `DIO` tăng `> 30 ngày` (`POL-FIN-002`) | `DSO`, `DIO`, `TK 131`, `152–156`, `2293`, `2294`, `F03` | *"Bao nhiêu % phải thu đã quá hạn > 90/180 ngày mà chưa trích lập dự phòng? Có hàng tồn kho hư hỏng/chậm luân chuyển hay giá vốn treo chưa kết chuyển không?"* — Yêu cầu biên bản đối chiếu công nợ & kiểm kê kho thực tế (`X04`). |
| **RF-FIN-03** | Dùng nợ ngắn hạn tài trợ tài sản dài hạn (`NWC < 0`, `Current Ratio < 1`) (`POL-FIN-007`) | `TSNH − NNH`, biến động tăng `TK 211`, `241`, `221/222` | *"Nguồn vốn dài hạn nào sẽ bù đắp phần thâm hụt vốn lưu động ròng? Doanh nghiệp có rút vốn vay lưu động đi đầu tư xây dựng nhà xưởng/mua đất không?"* — Kiểm tra rủi ro mất thanh khoản ngắn hạn và sai mục đích vốn (`POL-PUR-004`). |
| **RF-FIN-04** | Tiền mặt tại quỹ (`TK 111`) tồn số dư hàng chục tỷ đồng bất thường trong khi doanh nghiệp vẫn đi vay ngân hàng chịu lãi | `TK 111`, `TK 411`, `TK 341`, `TK 635` | *"Vì sao tồn quỹ tiền mặt lớn nhưng không nộp vào ngân hàng giảm dư nợ vay?"* — Nghi ngờ **vốn góp ảo / rút ruột vốn cho chủ doanh nghiệp dùng riêng**. Loại trừ tiền mặt tồn quỹ bất thường khi đánh giá đệm thanh khoản thực (`Cash Ratio`) và yêu cầu kiểm quỹ/chứng minh. |
| **RF-FIN-05** | Giao dịch mua bán hoặc số dư công nợ với bên liên quan chiếm tỷ trọng lớn (`Phải thu BLQ > 20%` hoặc `Doanh thu BLQ > 30%` — `POL-FIN-003`) | Thuyết minh BCTC, `TK 131`, `136`, `138`, `331`, `336`, `511` | *"Giá bán và kỳ hạn thanh toán cho công ty liên quan có theo điều kiện thị trường không, hay đang ghi nhận doanh thu nội bộ và dồn vốn vay từ bên vay sang công ty sân sau?"* — Đối chiếu dòng tiền thật trên `F04` và áp dụng `POL-PUR-003`. |
| **RF-FIN-06** | Phải thu khác (`TK 138`), Tạm ứng (`TK 141`) hoặc Trả trước cho người bán (`TK 331` dư Nợ) phình to kéo dài qua nhiều kỳ | Sổ chi tiết `F03` của `TK 138`, `141`, `331 (dư Nợ)` | *"Chi tiết từng cá nhân/đối tác nhận tạm ứng hoặc nhận tiền đặt cọc là ai, phục vụ hợp đồng nào, vì sao quá hạn chưa hoàn ứng/nhận hàng?"* — Cảnh giác khoản cho cổ đông vay không lãi ẩn dưới dạng tạm ứng/đặt cọc mua tài sản. |
| **RF-FIN-07** | Chi phí xây dựng cơ bản dở dang (`TK 241`) hoặc Chi phí SXKD dở dang (`TK 154`) treo nhiều năm không tăng không giảm | `TK 241`, `TK 154`, hồ sơ dự án `B04`, biên bản khảo sát `X04` | *"Dự án/công trình này còn đang triển khai hay đã đình trệ, vướng pháp lý hoặc thực chất là chi phí lỗ chưa kết chuyển?"* — Kiểm tra thực địa dự án/công trình và khả năng thu hồi vốn. |
| **RF-FIN-08** | Lợi nhuận dương nhờ Thu nhập tài chính (`TK 515`) hoặc Thu nhập khác (`TK 711`) đột biến, trong khi Lợi nhuận thuần từ HĐKD cốt lõi âm | KQKD (`Mã 20, 21, 24, 30, 31`), Thuyết minh `TK 515, 711` | *"Nếu loại bỏ khoản lãi bán tài sản/đánh giá lại một lần này thì hoạt động cốt lõi có tự nuôi sống và trả được lãi vay không?"* — Tính lại `Core EBITDA` và `ICR` sau chuẩn hóa (loại trừ thu nhập bất thường không lặp lại). |

### 4.2. Lưu ý trọng điểm khi soi BCTC theo 3 nhóm ngành (`P01 §5.2`)

- **Ngành Thương mại / Phân phối:** Tài sản tập trung ở `TK 131` và `TK 156`, biên lợi nhuận gộp mỏng, đòn bẩy `D/E` thường cao hơn sản xuất. Phải soi sâu **tốc độ vòng quay (`CCC`)**, chiết khấu thương mại/hỗ trợ bán hàng từ hãng, rủi ro hàng tồn kho mất giá theo mùa/công nghệ và giao dịch mua bán lòng vòng giữa các công ty thương mại liên kết để tạo doanh số ảo.
- **Ngành Sản xuất / Chế biến:** Tài sản cố định (`TK 211`) và nguyên vật liệu/thành phẩm (`TK 152, 155`) lớn. Phải đối chiếu sản lượng tiêu thụ điện/nước, công suất máy móc thực tế (`X04`), định mức tiêu hao nguyên vật liệu và chính sách khấu hao (kéo dài thời gian khấu hao bất thường để làm đẹp lợi nhuận).
- **Ngành Xây lắp / Thi công (thuộc nhóm Thận trọng `P01 §7.1`):** Đặc thù `TK 154` (chi phí công trình dở dang chưa nghiệm thu), `TK 131` (phải thu theo tiến độ và tiền bảo hành 5% giữ lại), người mua trả trước (`TK 131` dư Có) và cam kết bảo lãnh ngoại bảng lớn. Bắt buộc bóc tách **từng hợp đồng thi công (`B05`)**: tiến độ nghiệm thu A–B, hồ sơ thanh quyết toán, uy tín thanh toán của Chủ đầu tư và rủi ro công trình đội giá nguyên vật liệu làm âm biên lợi nhuận gộp.
