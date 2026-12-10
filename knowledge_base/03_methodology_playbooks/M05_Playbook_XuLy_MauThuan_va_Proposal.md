---
doc_id: M05_Playbook_XuLy_MauThuan_va_Proposal
title: "Playbook Xử lý Thiếu/Mâu thuẫn Chứng từ & Chuẩn Viết Credit Proposal"
authority_level: METHODOLOGY
pillar:
  - LEGAL
  - FINANCIAL
  - EXPOSURE
  - BUSINESS_PLAN
  - COLLATERAL
stages:
  - S1
  - S11
  - S12
effective_date: "2026-01-01"
status: EFFECTIVE
related_docs:
  - P01_DemoBank_Credit_Policy
  - P02_DemoBank_Collateral_Policy
---

# M05 — Playbook Xử lý Thiếu/Mâu thuẫn & Chuẩn Credit Proposal (S1, S11, S12)

> **Lưu ý thẩm quyền (`METHODOLOGY`):** Tài liệu này chuẩn hóa cách Analyst / Agent kiểm kê hồ sơ đầu vào (`S1`), xử lý khoảng trống hoặc xung đột dữ liệu, cấu trúc hóa lập luận có chứng cứ và tổng hợp Tờ trình tín dụng (`Credit Proposal`, `S11–S12`), bám sát khung nghiệp vụ dự án và chính sách `P01`, `P02`.

---

## 1. Kiểm kê hồ sơ đầu vào (`S1`) & Quy tắc xử lý thiếu / mâu thuẫn chứng từ

### 1.1. Quy tắc kiểm kê hồ sơ khi nhận case (`Document Inventory & Gap Log`)
Không bao giờ kết luận *"đã đủ hồ sơ"* chỉ vì thấy đủ số lượng hoặc tên tệp tin trong DMS. Với mỗi tài liệu tiếp nhận ở `S1`, phải kiểm tra 6 thuộc tính: **Đúng pháp nhân · Đúng kỳ/ngày hiệu lực · Đúng phiên bản mới nhất · Đủ chữ ký/con dấu/thẩm quyền · Đủ trang (đặc biệt là Thuyết minh BCTC và Phụ lục hợp đồng) · Chất lượng scan/OCR đọc được**.

- Khi phát hiện lỗi ở từng file riêng lẻ trong danh mục `document_inventory`, gắn thẻ chi tiết: `MISSING` (chưa nộp), `OUTDATED` (hết hiệu lực, ví dụ CIC > 30 ngày hoặc chứng thư định giá hết hạn), `WRONG_ENTITY` (của pháp nhân khác chưa có cầu nối), `WRONG_PERIOD` (sai năm/kỳ yêu cầu), `DUPLICATE` (trùng bản), `UNREADABLE` (mờ/cụt cột số liệu), `PENDING_VALIDATION` (bản dự thảo chưa ký đóng dấu).
- **Nguyên tắc rẽ nhánh độc lập:** Nếu thiếu một tài liệu chuyên biệt (ví dụ thiếu chứng thư định giá `C02` ở nhánh `S9`), chỉ tạm dừng kết luận nhánh phụ thuộc đó và **vẫn tiếp tục thẩm định các nhánh độc lập đã đủ chứng cứ** (ví dụ pháp lý `S2` hoặc BCTC `S6`). Chỉ hỏi bổ sung những tài liệu gắn trực tiếp với loại khoản vay theo `P01 §2.1`, không đòi tràn lan những hồ sơ không áp dụng.

### 1.2. Bảng quy tắc xử lý thiếu và mâu thuẫn chứng từ (Không nhảy cóc sang `PASS / FAIL`)

| Tình huống gặp phải | Nhãn trạng thái chuẩn | Hành động bắt buộc của Analyst / Agent |
|---|---|---|
| Thiếu tài liệu cốt lõi (`●` tại `P01 §2.1`) khiến không thể xác minh chủ thể, dư nợ hoặc phương án | `PENDING_DOCUMENT` | Ghi rõ mã hồ sơ thiếu (ví dụ `L03`, `F01`, `C02`), lý do cần cho câu hỏi nào, ai chịu trách nhiệm cung cấp; **tạm dừng kết luận nhánh chịu ảnh hưởng**, không đoán số thay thế (`P01 · POL-DOC-006`). |
| Có file trong hồ sơ nhưng sai kỳ, sai pháp nhân, thiếu trang trọng yếu hoặc scan mờ/lỗi OCR không khôi phục được | `SOURCE_UNFIT` | Ghi rõ locator file lỗi và yêu cầu bản gốc hợp lệ; **nghiêm cấm trích số liệu từ file `SOURCE_UNFIT`** làm căn cứ tính toán (`P01 · POL-DOC-005`). |
| Hai nguồn lệch số liệu nhưng giải thích và chứng minh được bằng khác biệt thời điểm (`as-of date`), phạm vi hợp nhất hoặc chứng từ giao dịch giữa kỳ | `EXPLAINED_DIFFERENCE` | Trình bày bảng cầu nối điều chỉnh (`Bridge Reconciliation`) và gắn locator chứng từ giải thích (khế ước mới, ủy nhiệm chi tất toán, quy định khác biệt kỳ thuế/kế toán). |
| Hai nguồn lệch số liệu nhưng chưa có chứng từ giải thích rõ nguyên nhân | `UNEXPLAINED_DIFFERENCE` | Đưa vào `gap_log` và danh sách câu hỏi chất vấn RM / khách hàng. Nếu chênh lệch dư nợ vượt ngưỡng `P01 · POL-EXP-002`, bắt buộc giải trình bằng chứng từ trước khi trình duyệt. |
| Không rõ phiên bản văn bản pháp luật áp dụng hoặc câu hỏi cần ngưỡng nội bộ không có trong `P01` / `P02` | `RULE_UNVERIFIED` | Hoãn kết luận đạt/không đạt về ngưỡng đó; nêu chính xác quy định/chính sách cần Legal hoặc Khối QLRR xác nhận. **Tuyệt đối cấm tự bịa ngưỡng cắt (cutoff).** |
| Dữ liệu, dòng tiền hoặc giao dịch có dấu hiệu bất thường (`Red Flag`) nhưng chưa đủ bằng chứng khẳng định bản chất | **Nhận định có điều kiện** | Đề xuất bước kiểm tra sâu hơn (sổ chi tiết `F03`, sao kê `F04`, khảo sát thực địa `X04`, chạy Stress Test); **không tự gán nhãn kết tội "gian lận / lừa đảo (`fraud`)"**. |
| Chứng cứ đã xác nhận vi phạm tiêu chí `KO`, tiêu chí `HARD` hoặc đồng thời `≥ 3 tiêu chí SOFT` | **Ghi nhận vi phạm & Phân luồng thẩm quyền** | Ghi rõ mã quy tắc bị vi phạm, mức độ (`KO / HARD / SOFT`), giá trị thực tế vs ngưỡng. Với `KO`: kiến nghị không cấp tín dụng (trừ khi quy tắc cho phép ngoại lệ rõ). Với `HARD` hoặc `≥ 3 SOFT`: cấu trúc biện pháp giảm thiểu và đề xuất cấp phê duyệt ngoại lệ theo `P01 §7.3, §7.4`. |

---

## 2. Chuẩn viết nhận định 6 lớp (`Evidence-Grounded Reasoning`)

Mỗi nhận định trọng yếu trong quá trình điều tra hoặc trong `Credit Proposal` phải tuân thủ cấu trúc **6 lớp truy nguyên chứng cứ** để người phản biện (`Independent Reviewer`) có thể kiểm tra lại ngay lập tức:

1. **Lớp 1 — Câu hỏi (`Question`):** Xác định rõ câu hỏi nghiệp vụ cụ thể đang cần trả lời (ví dụ: *"Nghị quyết hiện có đã đủ thẩm quyền cho đề nghị hạn mức 50 tỷ chưa?"* hoặc *"Dư nợ vay của khách hàng giữa BCTC và CIC có khớp nhau không?"*).
2. **Lớp 2 — Dữ kiện (`Facts`):** Nêu số liệu hoặc sự kiện nguyên bản trích từ hồ sơ, bắt buộc kèm đủ 4 thuộc tính: **Chủ thể + Con số & Đơn vị tính + Mốc thời gian (`Kỳ / As-of date`) + Phạm vi (`Riêng lẻ/Hợp nhất`, `Hạn mức/Dư nợ`)**.
3. **Lớp 3 — Đối chiếu (`Reconciliation`):** Đặt các dữ kiện cạnh nhau (giữa các tài liệu hồ sơ với nhau, và giữa dữ kiện hồ sơ với quy định tại `L01`–`L06`, `P01`–`P02`); trình bày phép tính hoặc bảng cầu nối thời gian.
4. **Lớp 4 — Đánh giá (`Assessment`):** Kết luận khách quan phần nào đã khớp, phần nào còn chênh lệch/chưa xác minh, phần nào phụ thuộc giả định dự báo (`Assumption`), và đối chiếu đạt hay vi phạm mã quy tắc nào (`KO / HARD / SOFT`).
5. **Lớp 5 — Hành động / Kiến nghị (`Action`):** Chỉ rõ bước xử lý cụ thể, kiểm chứng được: yêu cầu bổ sung chứng từ nào trước khi trình, điều chỉnh giảm hạn mức bao nhiêu, đưa thành Điều kiện trước giải ngân (`CP`) hay Cam kết sau giải ngân (`Covenant`), hoặc trình ngoại lệ lên cấp nào.
6. **Lớp 6 — Nguồn truy ngược (`Locator`):** Đính kèm địa chỉ tra cứu chính xác tới trang/bảng/mục của tài liệu hồ sơ và mã điều luật/chính sách (với `P01`/`P02` bắt buộc ghi rõ nhãn `SYNTHETIC`).

### Mẫu đoạn nhận định chuẩn 6 lớp

> - **Câu hỏi:** Dư nợ vay ngắn hạn và dài hạn của Công ty CP A tại các TCTD có khớp giữa BCTC, bảng kê tự khai và CIC không?
> - **Dữ kiện:** Thuyết minh BCTC riêng lẻ kiểm toán tại ngày `31/12/2025` ghi tổng dư nợ `TK 341` là `82,0 tỷ đồng` (ngắn hạn `62,0 tỷ`, dài hạn `20,0 tỷ`); Bảng kê tự khai ngày `15/03/2026` nêu tổng dư nợ `80,0 tỷ đồng`; Báo cáo CIC tra cứu ngày `18/03/2026` ghi tổng dư nợ toàn hệ thống là `95,0 tỷ đồng` (Nhóm 1) tại 3 TCTD, trong đó tại DemoBank khớp với Core Banking ngày `18/03/2026` là `35,0 tỷ đồng`.
> - **Đối chiếu:** Giữa `31/12/2025` và `18/03/2026`, chứng từ ủy nhiệm chi xác nhận khách hàng đã trả gốc định kỳ khoản vay dài hạn `2,0 tỷ đồng` (giải thích phần giảm từ `82,0 tỷ` xuống `80,0 tỷ`). Tuy nhiên, báo cáo CIC xuất hiện thêm khoản vay ngắn hạn `15,0 tỷ đồng` tại Ngân hàng X mà bảng kê tự khai ngày `15/03/2026` không liệt kê (`95,0 − 80,0 = 15,0 tỷ`, tương đương `15,8%` tổng dư nợ CIC).
> - **Đánh giá:** Phần biến động `−2,0 tỷ đồng` đạt trạng thái `EXPLAINED_DIFFERENCE`. Khoản chênh lệch `+15,0 tỷ đồng` tại Ngân hàng X thuộc diện nợ chưa kê khai (`UNDISCLOSED_DEBT`), đồng thời vượt ngưỡng giải trình bắt buộc (`> 5% tổng dư nợ` và `> 2 tỷ đồng`), phát sinh rủi ro trung thực thông tin và làm tăng nghĩa vụ trả nợ đầu vào cho bước `S6`/`S8`.
> - **Hành động:** Yêu cầu khách hàng cung cấp Hợp đồng tín dụng/Khế ước nhận nợ khoản `15,0 tỷ đồng` tại Ngân hàng X và giải trình lý do bỏ sót trước khi trình phê duyệt; cộng đầy đủ `15,0 tỷ đồng` vào tử số `Debt/EBITDA` và lịch trả nợ tại `S8`; áp dụng quy trình trình ngoại lệ theo quy định.
> - **Locator:** `[F01_BCTC_2025 · Thuyết minh mục V.16 trang 24]` · `[F03_BangKeNo_20260315 · Bảng 1]` · `[X01_CIC_20260318 · Mục 2.1]` · `[X02_Core_20260318]` · `[P01 · POL-EXP-002, POL-EXP-004, §7.4 · SYNTHETIC]`.

---

## 3. Nguyên tắc tách bạch 4 loại căn cứ trong lập luận

Trong mọi câu trả lời điều tra và tờ trình, Agent bắt buộc giữ ranh giới rạch ròi giữa **4 tầng căn cứ** sau — tuyệt đối không tráo đổi vai trò của chúng:

| Loại căn cứ | Bản chất & Vai trò | Ví dụ đúng | Quy tắc trích dẫn |
|---|---|---|---|
| **1. `Case Evidence`** *(Chứng cứ hồ sơ)* | Dữ liệu thực tế gắn với khách hàng cụ thể (`A01`–`X04`), dùng để chứng minh *"sự kiện/con số gì đang diễn ra ở hồ sơ này"*. | Số dư `TK 131` trên BCTC 2025 là 48 tỷ; Nghị quyết số 02/NQ-HĐQT duyệt vay 30 tỷ. | Ghi rõ mã file, trang/bảng, chủ thể và ngày hiệu lực (`as-of date`). |
| **2. `Statutory Law / Internal Policy`** *(Căn cứ quy phạm & chính sách)* | Hệ quy chiếu để xét tính hợp pháp và sự phù hợp khẩu vị rủi ro. Phải tuân thủ thứ bậc: **`STATUTORY_LAW` (`L01`–`L06`) > `SYNTHETIC_POLICY` (`P01`, `P02`)**. | Điều 8 Thông tư 39 cấm cho vay các nhu cầu vốn...; Chính sách giả lập DemoBank quy định `D/E` ngành Sản xuất `≤ 2,5`. | Luật trích đúng tên văn bản & Điều/Khoản. Chính sách `P01`/`P02` **bắt buộc ghi rõ là chính sách nội bộ giả lập DemoBank (`SYNTHETIC`)**, không gọi là quy định pháp luật. |
| **3. `Calculation`** *(Phép tính tái lập được)* | Phép biến đổi toán học minh bạch từ các đầu vào `Case Evidence` theo công thức chuẩn tại `P01`/`M03`/`M04`. | `Current Ratio = 120,0 ÷ 96,0 = 1,25 lần`; `DSO = (44,0 ÷ 220,0) × 365 = 73 ngày`. | Luôn trình bày cả công thức/số đầu vào lẫn kết quả để Reviewer tự bấm máy kiểm lại được. |
| **4. `Analyst Judgment`** *(Nhận định & Kiến nghị có điều kiện)* | Đánh giá chuyên môn tổng hợp các rủi ro, độ tin cậy của giả định dự báo và đề xuất cấu trúc khoản vay. | Kiến nghị giảm hạn mức từ 50 tỷ xuống 38 tỷ kèm điều kiện giải ngân trực tiếp 100% cho nhà cung cấp. | Diễn đạt đúng vai trò **kiến nghị thẩm định**, không viết như quyết định phê duyệt cuối cùng của cấp có thẩm quyền. |

### 4 lỗi tráo đổi căn cứ nghiêm cấm
1. **Lấy ngưỡng giả lập hoặc công thức Playbook làm Luật:** Trình bày ngưỡng `LTV 70%` của `P02` hay ngưỡng `DSCR ≥ 1,25` của `P01` như thể đó là quy định bắt buộc của Ngân hàng Nhà nước.
2. **Lấy lời tự khai của khách hàng làm sự thật đã kiểm chứng:** Chép nguyên câu *"Doanh thu năm tới dự kiến tăng 60% nhờ thị trường phục hồi"* trong `B03` thành dữ kiện chắc chắn (`Fact`) mà không gắn nhãn *Giả định của khách hàng chưa có hợp đồng chứng minh*.
3. **Đưa ra kết quả phép tính không kèm đầu vào:** Chỉ viết *"Debt/EBITDA của công ty là 3,8 lần (Đạt)"* mà không nêu `Debt` gồm những khoản nào (đã cộng khoản vay mới và nợ CIC chưa) và `EBITDA` tính từ năm nào.
4. **Hợp thức hóa thiếu hụt chứng cứ bằng suy đoán:** Khi thiếu báo cáo CIC của công ty liên quan hoặc thiếu tờ khai thuế, tự suy đoán là *"không phát sinh nợ xấu / thuế khớp BCTC"* thay vì ghi `NOT_OBSERVABLE` hoặc `PENDING_DOCUMENT`.

---

## 4. Cấu trúc Credit Proposal tham chiếu (17 mục — S11 & S12)

### 4.1. Bảng hướng dẫn chi tiết 17 mục của Credit Proposal

| # | Mục tờ trình | Đầu vào & Bước tạo | Nội dung bắt buộc & Kết luận có điều kiện Analyst phải trình bày | Bẫy thường gặp cần tránh khi bị phản biện (`S12`) |
|---:|---|---|---|---|
| **1** | **Customer** *(Thông tin khách hàng & Pháp lý)* | `A01–A02`, `L01–L04`; `S1–S2` (`M01 §1, §3`) | Tên đầy đủ, MST, loại hình, lịch sử thành lập & số năm hoạt động thực tế (`POL-CUS-002`), vốn điều lệ đăng ký vs vốn thực góp, người đại diện PL, thẩm quyền ký & nghị quyết vay, giấy phép ngành có điều kiện và các điểm pháp lý còn chờ bổ sung. | Chép vốn điều lệ trên ĐKKD làm vốn thực có; quên đối chiếu trần số tiền trên Nghị quyết với đề nghị mới nhất. |
| **2** | **Ownership / Related parties** *(Cấu trúc sở hữu & Bên liên quan)* | `L05`, `L01`, `F01`, `X02–X03`; `S3` (`M01 §2`) | Bảng `entity_map_at_T` tại ngày thẩm định (cổ đông ≥ 5%, mẹ/con/liên kết/cùng chủ kiểm soát, bên bảo đảm), kiểm tra đối tượng cấm/hạn chế cấp tín dụng (`Điều 134, 135 Luật TCTD 2024`), tách rõ quan hệ đã xác minh độc lập vs chưa xác minh. | Bỏ sót sự kiện chuyển nhượng cổ phần/thoái vốn sau ngày BCTC hoặc tin hoàn toàn vào sơ đồ tự khai. |
| **3** | **Business overview** *(Mô hình hoạt động kinh doanh)* | `B01–B02`, `X04`; `S5` (`M04 §1`) | Sản phẩm/dịch vụ chính, cơ cấu doanh thu, chu kỳ `Mua → SX/Kho → Bán → Thu tiền`, Top khách hàng & nhà cung cấp, năng lực nhà xưởng/thiết bị/nhân sự xác nhận qua khảo sát thực địa `X04`. | Kể lại hồ sơ giới thiệu doanh nghiệp mà không gắn với năng lực thực tế và rủi ro tập trung đối tác. |
| **4** | **Industry** *(Phân tích ngành & Khẩu vị rủi ro)* | `B05`, `L04`, `P01 §7.1`; `S2/S5` | Xác định phân loại ngành theo `P01 §7.1` (*Khuyến khích / Thận trọng / Hạn chế / Cấm*), triển vọng cung–cầu, biến động giá đầu vào/đầu ra, rào cản pháp lý/môi trường (`POL-ESG-001`) tác động trực tiếp tới biên lợi nhuận và dòng tiền của bên vay. | Viết nhận định vĩ mô chung chung không liên kết với rủi ro cụ thể của khách hàng hoặc quên áp điều kiện siết chặt của ngành *Thận trọng*. |
| **5** | **Historical financials** *(Dữ liệu tài chính lịch sử)* | `F01–F03`; `S6` (`M03 §1`) | Bảng tóm tắt BCĐKT, KQKD, LCTT tối thiểu 2 năm + kỳ gần nhất đã chuẩn hóa cùng đơn vị tiền, ghi rõ phạm vi (riêng lẻ/hợp nhất), đơn vị kiểm toán, ý kiến kiểm toán (`POL-FIN-006`) và các bút toán hồi tố/chuẩn hóa nếu có. | Trộn số liệu BCTC hợp nhất với riêng lẻ hoặc bỏ qua ý kiến kiểm toán ngoại trừ. |
| **6** | **Financial analysis** *(Phân tích chất lượng tài chính)* | `F01–F04`; `S6` (`M03 §2–§4`) | Bảng chỉ số Thanh khoản, Đòn bẩy, `CCC` (`DSO, DIO, DPO`), Sinh lời, `CFO`, `ICR`, `DSCR` so với ngưỡng ngành `P01 §5.2`; kết quả đối chiếu tam giác `BCTC ↔ Thuế GTGT/TNDN ↔ Sao kê` (`POL-FIN-004, 005`); giải thích rõ mọi cảnh báo `POL-FIN-*`. | Chỉ liệt kê tỷ số tăng/giảm cơ học mà không giải thích nguyên nhân kinh tế hoặc bỏ qua tình trạng *lãi dương nhưng `CFO` âm*. |
| **7** | **Existing banking relationships** *(Quan hệ tín dụng hiện hữu)* | `X01–X03`, `F01`, `F03`; `S4` (`M02 §1, §3`) | Bảng đối chiếu dư nợ, hạn mức, bảo lãnh/L/C tại từng TCTD kèm `as-of date`, nhóm nợ hiện tại và lịch sử phân loại nợ/cơ cấu nợ 12–60 tháng (`POL-CIC-001..009`), nhãn đối chiếu (`MATCHED`, `EXPLAINED`, `UNEXPLAINED`, `UNDISCLOSED`), tỷ trọng dòng tiền hiện đi qua DemoBank. | Không ghi ngày tra cứu CIC; bỏ sót nợ phi TCTD hoặc cam kết ngoại bảng. |
| **8** | **Requested facility** *(Chi tiết khoản cấp tín dụng đề nghị)* | `A01–A02`; `S0/S1/S7` | Số tiền/hạn mức khách hàng đề nghị vs cấu trúc Analyst kiến nghị: loại hình cấp tín dụng, đồng tiền, thời hạn HMTD / thời hạn khế ước / ân hạn, lãi suất/phí tham chiếu, phương thức giải ngân và lịch trả gốc/lãi. | Ghi thiếu lịch sử điều chỉnh đề nghị giữa các phiên bản `A02` hoặc không tách hạn mức vay với hạn mức bảo lãnh/L/C. |
| **9** | **Purpose of borrowing** *(Mục đích vay & Thẩm định nhu cầu vốn)* | `B02–B05`, `L01_TT39`, `P01 §6.1–6.2`; `S7` (`M04 §2`) | Kết luận tính hợp pháp của mục đích vay (`Điều 7, 8 TT 39`, `POL-PUR-*`), bảng tính chi tiết nhu cầu VLĐ / từng món / TMĐT dự án, phần vốn tự có đối ứng đã chứng minh, phần chi phí bị loại trừ do thiếu chứng từ/không hợp lệ. | Không trình bày phép tính nhu cầu vốn tái lập được hoặc chấp nhận vốn tự có từ nguồn tăng vốn ảo. |
| **10** | **Repayment source** *(Nguồn trả nợ & Stress Test)* | `B03`, `F01–F04`, lịch nợ; `S8` (`M04 §3`) | Phân tích nguồn trả nợ chính (`CFADS` từ HĐKD/dự án — `POL-REP-004`), bảng dòng tiền theo kỳ, kiểm tra trùng điểm đáo hạn (`POL-REP-006`), kết quả các kịch bản Stress Test bắt buộc (`POL-REP-005`) và nguồn trả nợ phụ. | Đánh đồng lợi nhuận kế toán với tiền trả nợ hoặc lấy TSBĐ thay thế cho phân tích dòng tiền trả nợ chính. |
| **11** | **Collateral** *(Tài sản bảo đảm)* | `C01–C02`, `P02`; `S9` | Mô tả từng TSBĐ, chủ sở hữu, tình trạng pháp lý & đăng ký giao dịch bảo đảm, **tách rõ 3 mức giá** (*Giá KH kê khai · Giá định giá & ngày hiệu lực · Giá trị được chấp nhận sau nhân LTV chuẩn & điều chỉnh `P02 §1.5`*), tổng tỷ lệ bảo đảm và hạn chế thanh khoản. | Lấy giá khách hàng tự khai làm giá trị bảo đảm; quên trừ điểm % LTV cho tài sản hình thành từ vốn vay/bên thứ ba/ngành Thận trọng; dùng chứng thư định giá hết hạn. |
| **12** | **Credit exposure** *(Tổng hợp Exposure & Giới hạn cấp tín dụng)* | `L05`, `X01–X03`, `L02_Luat_TCTD`, `P01 §4.3`; `S3–S4/S10` (`M02 §2`) | Bảng tổng hợp Exposure sau dedup của (a) riêng khách hàng và (b) cả nhóm khách hàng liên quan tại DemoBank và toàn hệ thống; đối chiếu trần luật định (`Điều 136 Luật TCTD 2024`, `POL-LIM-001`), trần nội bộ 8% / 12% vốn tự có DemoBank (`POL-LIM-002`) và trần tổng nợ hệ thống ≤ 3× VCSH (`POL-LIM-004`). | Cộng trùng Limit với Outstanding hoặc bỏ sót nghĩa vụ bảo lãnh/nhóm liên quan. |
| **13** | **Risk rating** *(Xếp hạng tín dụng nội bộ)* | Hệ thống Rating / KYC / `X03`; `S10` | Điểm số, hạng tín dụng nội bộ, kỳ dữ liệu BCTC dùng để chấm, ngày hiệu lực và ý nghĩa đối với điều kiện cấp tín dụng (ví dụ điều kiện xét vay không TSBĐ `POL-UNS-001`). **Nếu hồ sơ chưa có kết quả từ hệ thống Rating → ghi `NOT_OBSERVABLE / PENDING`, cấm tự bịa hạng.** | Tự suy diễn hạng tín dụng `AA/AAA` khi hệ thống chưa cung cấp bản chấm điểm hợp lệ. |
| **14** | **Key risks** *(Danh mục rủi ro trọng yếu)* | `risk_issue_register`; `S2–S10` | Tổng hợp toàn bộ các rủi ro trọng yếu xếp theo mức độ ảnh hưởng (Pháp lý, Tín dụng/CIC, Tài chính, Phương án/Dòng tiền, TSBĐ, Ngành/ESG), gắn rõ chứng cứ, độ chắc chắn và phân loại vi phạm (`KO / HARD / SOFT`) hoặc khoảng trống dữ liệu còn mở. | Giấu các cảnh báo `SOFT` hoặc viết rủi ro chung chung không gắn với số liệu của case. |
| **15** | **Mitigants** *(Biện pháp giảm thiểu rủi ro)* | `S7–S10`, ý kiến Legal/Valuation/Risk | Ánh xạ **1–1** từng rủi ro ở Mục 14 với biện pháp kiểm soát cụ thể, khả thi (ví dụ: rủi ro lệch dòng tiền → giải ngân trực tiếp cho nhà cung cấp + thu nợ từ tài khoản chuyên thu của chủ đầu tư; rủi ro `DSCR` sau stress mỏng → lập quỹ dự phòng trả nợ / bảo lãnh công ty mẹ). | Nêu biện pháp giảm thiểu sáo rỗng (*"theo dõi sát khách hàng"*) không có cơ chế kiểm chứng thực thi. |
| **16** | **Covenants / conditions** *(Điều kiện phê duyệt & Cam kết)* | `P01 §8`, `P02 §4`; `S8–S10` | Tách rõ 3 nhóm có tiêu chí đo lường cụ thể: **(a) Điều kiện tiên quyết trước giải ngân lần đầu (`CP` — công chứng, đăng ký GDBĐ, lưu bản gốc GCN, bổ sung nghị quyết/ĐTM)**; **(b) Điều kiện từng lần giải ngân (chứng từ mục đích, tỷ lệ giải ngân trực tiếp ≥ 70%, vốn tự có đối ứng)**; **(c) Cam kết sau giải ngân (cam kết luân chuyển dòng tiền, duy trì `D/E` & `DSCR`, hạn chế chia cổ tức, nộp BCTC định kỳ)**. | Viết điều kiện mơ hồ không có con số, thời hạn kiểm tra và đơn vị hậu kiểm, hoặc đẩy lỗi `KO` sang điều kiện sau giải ngân. |
| **17** | **Recommendation** *(Kiến nghị thẩm định & Cấp phê duyệt)* | Tổng hợp Mục 1–16, `P01 §7.3–7.4`; `S11` | Nêu rõ kiến nghị của Analyst: **Đề xuất chấp thuận có điều kiện / Đề xuất điều chỉnh giảm quy mô – cấu trúc lại / Tạm dừng chờ bổ sung chứng từ (`PENDING_DOCUMENT`) / Kiến nghị từ chối (nếu vi phạm `KO`)**; liệt kê đầy đủ danh mục ngoại lệ `HARD`/`≥ 3 SOFT` cần trình và chỉ định đúng **cấp có thẩm quyền phê duyệt** theo ma trận `P01 §7.3`. | Kiến nghị "đề xuất duyệt nguyên đề nghị" trong khi ở Mục 9/10/11 còn treo vi phạm chưa xử lý, hoặc xác định sai cấp thẩm quyền ngoại lệ. |

### 4.2. Quy trình kiểm soát tính nhất quán & phản hồi phản biện (`S11 → S12`)
1. **Kiểm tra đồng bộ chéo (`Cross-Section Consistency Check`) trước khi xuất tờ trình:**
   - Mọi con số ở Mục 8 & Mục 17 (Kiến nghị) phải khớp tuyệt đối với tử số `Debt/EBITDA` (Mục 6), dòng nghĩa vụ nợ mới trong bảng dòng tiền & Stress Test (Mục 10), tỷ lệ LTV / dư địa TSBĐ (Mục 11) và tổng Exposure so trần giới hạn (Mục 12).
   - Mọi điểm còn thiếu trong `gap_log` và mọi vi phạm `HARD/SOFT` ở các mục chuyên môn phải xuất hiện đầy đủ trong Mục 14–17 (không được "rơi rụng" ở phần kết luận).
2. **Nguyên tắc cập nhật dây chuyền khi Reviewer phản biện ở `S12`:**
   - Khi Independent Reviewer hoặc cấp thẩm quyền yêu cầu thay đổi cấu trúc khoản vay (ví dụ: hạ hạn mức từ `40 tỷ` xuống `30 tỷ`, rút ngắn thời hạn từ `7 năm` xuống `5 năm`, hoặc loại bỏ 01 TSBĐ chưa đủ pháp lý), Analyst phải **tính lại toàn bộ các mục phụ thuộc** (lịch trả gốc mỗi kỳ → `DSCR` kịch bản cơ sở & Stress Test ở Mục 10 → tỷ lệ bảo đảm ở Mục 11 → tổng Exposure & cấp thẩm quyền ở Mục 12, 17) và ghi rõ lịch sử thay đổi phiên bản (`Change Log` giữa `proposal_v1` và `proposal_v2`).
