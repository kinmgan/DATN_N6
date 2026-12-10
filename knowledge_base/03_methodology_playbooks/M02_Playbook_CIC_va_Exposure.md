---
doc_id: M02_Playbook_CIC_va_Exposure
title: "Playbook Đối chiếu CIC, Lịch sử Tín dụng & Tổng hợp Exposure"
authority_level: METHODOLOGY
pillar:
  - FINANCIAL
  - EXPOSURE
stages:
  - S4
  - S10
effective_date: "2026-01-01"
status: EFFECTIVE
related_docs:
  - L02_Luat_TCTD_2024_extract
  - L04_TT31_phan_loai_no
  - L05_TT15_CIC
  - P01_DemoBank_Credit_Policy
  - R02_Banking_Glossary_and_Source_Semantics
---

# M02 — Playbook Đối chiếu CIC & Tổng hợp Exposure (S4, S10)

> **Lưu ý thẩm quyền (`METHODOLOGY`):** Tài liệu này hướng dẫn quy trình kỹ thuật đối chiếu dư nợ đa nguồn, nhận diện lịch sử nợ và chống cộng trùng khi tính tổng mức cấp tín dụng (`Exposure`). Playbook này **không tự đặt trần giới hạn hay quy định phân loại nợ** — mọi ngưỡng và quy định pháp lý tham chiếu trực tiếp `L02_Luat_TCTD_2024_extract`, `L04_TT31_phan_loai_no`, `L05_TT15_CIC` và `P01_DemoBank_Credit_Policy` (§4).

---

## 1. Quy trình đối chiếu chéo 4 nguồn dữ liệu dư nợ

Tại giai đoạn `S4`, Analyst / Agent không được nhìn một con số tổng trên CIC rồi kết luận ngay, mà phải đối chiếu chéo tối thiểu các nguồn theo quy trình 5 bước (`P01 · POL-EXP-001`):

### Bước 1 — Kiểm tra hiệu lực & chốt mốc thời gian (`as-of date`) của từng nguồn

| Nguồn dữ liệu | Mã hồ sơ | Thông tin mốc thời gian cần ghi nhận | Lưu ý kỹ thuật khi đọc |
|---|---|---|---|
| **Báo cáo CIC** | `X01` | *Ngày tra cứu* & *Kỳ dữ liệu các TCTD báo cáo gần nhất* | Kiểm tra ngày tra cứu cách ngày trình duyệt **≤ 30 ngày** (`P01 · POL-DOC-001`). Lưu ý độ trễ cập nhật dữ liệu định kỳ của TCTD lên CIC theo `L05_TT15_CIC` (khoản vay vừa giải ngân hoặc vừa tất toán vài ngày trước có thể chưa kịp phản ánh). |
| **Core Banking nội bộ** | `X02` | *Ngày/giờ trích xuất dữ liệu thực tế tại ngân hàng mình* | Phản ánh chính xác tới từng ngày đối với hạn mức, dư nợ vay, bảo lãnh, L/C, lãi quá hạn **tại DemoBank**, nhưng không thấy dư nợ tại các TCTD khác. |
| **Thuyết minh BCTC** | `F01` | *Ngày kết thúc kỳ kế toán* (ví dụ 31/12/2025 hoặc 30/06/2026) | Đọc chi tiết Thuyết minh `TK 341` (Vay và nợ thuê tài chính ngắn hạn & dài hạn): danh sách từng ngân hàng/chủ nợ, số dư đầu kỳ, phát sinh tăng, phát sinh giảm, số dư cuối kỳ, TSBĐ. |
| **Bảng kê dư nợ tự khai / Sổ chi tiết** | `F03` | *Ngày chốt bảng kê do khách hàng lập khi nộp hồ sơ* | Bổ sung chi tiết từng khế ước, lãi suất, lịch đáo hạn gốc và các khoản vay ngoài TCTD (vay cá nhân, vay bên liên quan, thuê tài chính, phát hành trái phiếu) nếu có. |

### Bước 2 — Ghép đúng định danh pháp nhân & mở rộng sang nhóm liên quan (`entity_map_at_T`)
- Kiểm tra chéo bộ khóa định danh: `MST` ↔ `Mã khách hàng CIC` ↔ `CIF trên Core Banking` ↔ `Tên pháp nhân trên BCTC riêng lẻ`. Tuyệt đối tránh ghép nhầm chi nhánh hạch toán phụ thuộc hoặc công ty cùng nhóm có tên gần giống.
- Mở rộng phạm vi tra cứu `X01` và `X02` cho toàn bộ các chủ thể bắt buộc theo `P01 §4.1`:
  1. Pháp nhân vay vốn;
  2. Người đại diện theo pháp luật;
  3. Thành viên góp vốn / cổ đông chi phối;
  4. Bên bảo lãnh / bên thứ ba có TSBĐ;
  5. Các doanh nghiệp trong nhóm khách hàng liên quan đã lập tại `entity_map_at_T` (`S3`, `P01 · POL-LEG-007`).

### Bước 3 — Phân rã theo từng loại nghĩa vụ cấp tín dụng
Không gộp chung mọi con số thành một cột duy nhất khi chưa phân loại:
- **Nghĩa vụ nội bảng (On-balance sheet):** Cho vay ngắn hạn, cho vay trung – dài hạn, chiết khấu có truy đòi, bao thanh toán, cho thuê tài chính, dư nợ thẻ tín dụng doanh nghiệp, trái phiếu doanh nghiệp chưa niêm yết do TCTD nắm giữ, các khoản **trả thay cam kết ngoại bảng** (`L04_TT31_phan_loai_no` Điều 1).
- **Cam kết ngoại bảng (Off-balance sheet):** Bảo lãnh dự thầu, bảo lãnh thực hiện hợp đồng, bảo lãnh thanh toán, bảo lãnh tạm ứng, L/C trả ngay, L/C trả chậm. *(Lưu ý: Nghiệp vụ UPAS L/C / L/C trả chậm có điều khoản thanh toán ngay theo điểm n khoản 1 Điều 1 `L04_TT31_phan_loai_no` phải được nhận diện đúng bản chất rủi ro tín dụng theo quy định phân loại nợ).*
- **Nợ vay phi TCTD (trên `F01`/`F03`):** Vay cổ đông, vay cá nhân, vay công ty mẹ/con — các khoản này **không xuất hiện trên CIC** nhưng bắt buộc phải tách riêng để đưa vào nghĩa vụ dòng tiền trả nợ ở `S6` và `S8`.

### Bước 4 — Lập bảng cầu nối biến động giữa kỳ (`Bridge Reconciliation`)
Khi ngày khóa sổ BCTC ($T_{BCTC}$) khác ngày tra cứu CIC/Core ($T_{CIC}$), thiết lập phép kiểm cân đối cho từng TCTD:

$$\text{Dư nợ kỳ vọng tại } T_{CIC} = \text{Dư nợ BCTC tại } T_{BCTC} + \sum \text{Giải ngân mới}_{(T_{BCTC} \to T_{CIC})} - \sum \text{Trả gốc / Tất toán}_{(T_{BCTC} \to T_{CIC})} \pm \Delta \text{Tỷ giá}$$

- Đối chiếu $\text{Dư nợ kỳ vọng tại } T_{CIC}$ với số thực tế trên `X01` (với TCTD khác) và `X02` (với DemoBank).
- Tính chênh lệch tuyệt đối và tương đối: $\Delta = |\text{Dư nợ CIC/Core} - \text{Dư nợ tự khai/kỳ vọng}|$ để kiểm tra ngưỡng giải trình bắt buộc tại `P01 · POL-EXP-002` (`> 5% tổng dư nợ` hoặc `> 2 tỷ đồng`, lấy số nhỏ hơn).

### Bước 5 — Kiểm tra phân loại nhóm nợ & lịch sử trả nợ
- Kiểm tra nhóm nợ hiện tại (Nhóm 1 đến Nhóm 5) và nguyên tắc điều chỉnh theo kết quả phân loại nhóm nợ cao nhất từ CIC theo `L04_TT31_phan_loai_no`.
- Quét lịch sử tối thiểu **12 – 60 tháng** trên `X01` và `X02`/`X03` để đối chiếu đầy đủ các mốc tại `P01 §4.1`:
  - Đang có nợ nhóm 2 (`POL-CIC-001`) hoặc nợ xấu nhóm 3–5 (`POL-CIC-002` — KO);
  - Lịch sử phát sinh nợ nhóm 2 trong **12 tháng** gần nhất: số lần phát sinh, số ngày quá hạn tối đa, nguyên nhân kỹ thuật hay thiếu hụt dòng tiền (`POL-CIC-003`);
  - Lịch sử nợ nhóm 3–5 trong **36 tháng** (`POL-CIC-004` — KO) hoặc giai đoạn **> 36 đến 60 tháng** (`POL-CIC-005`);
  - Nợ được **cơ cấu lại thời hạn trả nợ** trong **24 tháng** gần nhất (`POL-CIC-006`);
  - Tình trạng nợ xấu của người đại diện/cổ đông chi phối/bên bảo lãnh (`POL-CIC-007`) và doanh nghiệp cùng nhóm liên quan (`POL-CIC-008`);
  - Số lượng TCTD đang có quan hệ tín dụng đồng thời (`POL-CIC-009`).

---

## 2. Quy tắc chống cộng trùng (Deduplication) & tách phạm vi

Khi tổng hợp `Credit Exposure` cho một khách hàng đơn lẻ và nhóm khách hàng liên quan ở `S4` và `S10`, Agent bắt buộc áp dụng **5 quy tắc chống cộng trùng** sau (`P01 · POL-EXP-003`):

### 2.1. Hạn mức (Approved Limit) ≠ Dư nợ thực tế (Outstanding) ≠ Room chưa rút (Undrawn)
- **Không bao giờ cộng Hạn mức được cấp với Dư nợ đang sử dụng của cùng một hợp đồng hạn mức.**
- Phân biệt mục đích sử dụng của hai thước đo:
  - **Khi đo Dư nợ thực tế toàn hệ thống tại ngày `T`** (ví dụ kiểm tra đòn bẩy nợ vay thực tế hoặc tỷ trọng dư nợ DemoBank / toàn hệ thống `P01 · POL-LIM-003, POL-LIM-004`): dùng `Tổng dư nợ nội bảng đang rút + Số dư bảo lãnh/L/C đang phát hành còn hiệu lực` (+ khoản vay mới dự kiến tăng thêm).
  - **Khi đo Tổng mức cấp tín dụng tại DemoBank để kiểm tra trần giới hạn đơn lẻ & nhóm liên quan** (`L02_Luat_TCTD_2024_extract` Điều 136; `P01 · POL-LIM-001, POL-LIM-002`): tính trên **tổng mức cam kết cấp tín dụng tại DemoBank** (gồm hạn mức tín dụng còn hiệu lực được phép rút + dư nợ các khoản cho vay từng lần ngoài hạn mức + số dư cam kết bảo lãnh/L/C ngoài hạn mức + hạn mức/khoản cấp mới đang trình, sau khi trừ phần hạn mức cũ được thay thế).

### 2.2. Hạn mức tổng hợp đa nghiệp vụ (Multi-option / Sub-limits) & Khoản nhận nợ bắt buộc
- Một Hợp đồng HMTD tổng `100 tỷ` có thể cho phép rút tối đa `80 tỷ cho vay` và `50 tỷ mở L/C hoặc bảo lãnh` (cộng trần các hạn mức con = 130 tỷ, nhưng tổng dư nợ quy đổi mọi thời điểm không vượt `Master Limit 100 tỷ`). Khi tính tổng mức cam kết, chỉ lấy **Master Limit `100 tỷ`**, không cộng gộp `80 + 50 = 130 tỷ`.
- Khi một L/C hoặc thư bảo lãnh đáo hạn mà ngân hàng đã giải ngân cho vay/trả thay để thanh toán (chuyển từ ngoại bảng sang dư nợ nội bảng): kiểm tra mã tham chiếu giao dịch trên `X02` để đảm bảo cam kết ngoại bảng cũ đã giảm tương ứng, **không cộng cả cam kết ngoại bảng cũ lẫn khoản vay nhận nợ mới**.

### 2.3. Tách bạch BCTC Hợp nhất vs BCTC Riêng lẻ
- BCTC hợp nhất của Công ty mẹ (`F01 - Consolidated`) đã cộng gộp dư nợ vay ngân hàng của toàn bộ các công ty con và loại trừ các khoản vay mượn nội bộ giữa mẹ – con.
- **Cấm 2 lỗi phổ biến:**
  1. Lấy tổng `TK 341` trên BCTC hợp nhất coi là nghĩa vụ nợ trực tiếp của riêng pháp nhân Công ty mẹ khi đối chiếu với CIC của riêng Công ty mẹ.
  2. Lấy tổng nợ vay trên BCTC hợp nhất cộng thêm dư nợ CIC của các Công ty con khi tính tổng nợ nhóm (gây cộng đúp toàn bộ dư nợ công ty con).
- **Cách làm đúng:** Khi tính `related_group_exposure`, tổng hợp từ dư nợ **riêng lẻ đã xác minh** của từng pháp nhân độc lập trong `entity_map_at_T`, sau đó khử trùng các cam kết bảo lãnh chéo theo Mục 2.4.

### 2.4. Khử trùng Bảo lãnh chéo trong cùng nhóm liên quan
- Giả sử Công ty Con B vay `40 tỷ` tại ngân hàng và Công ty Mẹ A ký **bảo lãnh doanh nghiệp** cho chính khoản vay `40 tỷ` đó:
  - Lưu ý phạm vi: Bảo lãnh doanh nghiệp của A (`COL-GUA-02` tại `P02`) không phải bảo lãnh ngân hàng do TCTD phát hành, nhưng có thể được thuyết minh ở nghĩa vụ tiềm tàng của A.
  - Khi tính tổng dư nợ tín dụng của **cả nhóm (A + B)** tại TCTD, nghĩa vụ gốc chỉ là **40 tỷ** (không tính thành `40 tỷ ở B + 40 tỷ ở A = 80 tỷ`).
- Tương tự, nếu một tài sản chung của nhóm bảo đảm cho nhiều nghĩa vụ đã tính trong dư nợ của A và B, không cộng lại giá trị nghĩa vụ từ phía hồ sơ tài sản bảo đảm.

### 2.5. Phân biệt Đề xuất cấp mới bổ sung vs Tái cấp / Gia hạn hạn mức hiện hữu
- Kiểm tra rõ trên `A01`/`A02`: Khoản đề nghị `X tỷ` lần này là **(a) Cấp thêm mới** bên cạnh hạn mức cũ, hay **(b) Cấp lại/nâng hạn mức thường niên** thay thế hạn mức cũ `Y tỷ` sắp hết hạn.
  - Nếu là cấp thêm mới: $\text{Exposure sau đề xuất} = \text{Exposure hiện hữu} + X$.
  - Nếu là thay thế/nâng hạn mức cũ $Y$ lên $X$: $\text{Exposure sau đề xuất} = \text{Exposure hiện hữu} - Y + X$.

---

## 3. Phân loại trạng thái chênh lệch dư nợ

Mọi khoản mục khi đối chiếu giữa `X01`, `X02`, `F01`, `F03` phải được gán một trong 5 nhãn chuẩn sau (không bỏ qua khoản lệch và không tự suy diễn gian lận khi chưa xác minh):

| Trạng thái | Điều kiện gán nhãn | Yêu cầu chứng cứ / hành động tiếp theo |
|---|---|---|
| `MATCHED` | Số liệu khớp giữa các nguồn sau khi quy về cùng `as-of date`, cùng pháp nhân và cùng loại nghĩa vụ (hoặc sai số làm tròn đơn vị không đáng kể). | Ghi rõ locator của các nguồn đã đối chiếu (`X01` trang..., `X02` bảng..., `F01` thuyết minh...). |
| `EXPLAINED_DIFFERENCE` | Có chênh lệch số học nhưng giải thích và chứng minh được hoàn toàn bằng chứng từ (độ trễ kỳ báo cáo CIC, khế ước mới giải ngân/tất toán sau ngày BCTC, khoản vay cá nhân/nội bộ ngoài phạm vi CIC, đánh giá lại tỷ giá...). | Lập bảng cầu nối điều chỉnh (`Bridge table`) và đính kèm locator chứng từ giải thích (ủy nhiệm chi tất toán, khế ước nhận nợ mới). |
| `UNEXPLAINED_DIFFERENCE` | Chênh lệch giữa các nguồn chưa có chứng từ giải thích rõ nguyên nhân. | Đưa vào `gap_log`. Nếu vượt ngưỡng `P01 · POL-EXP-002` (`> 5% tổng dư nợ` hoặc `> 2 tỷ đồng`), bắt buộc yêu cầu khách hàng giải trình bằng chứng từ trước khi trình phê duyệt (HARD). |
| `UNDISCLOSED_DEBT` | Khoản vay hoặc cam kết tín dụng tại TCTD khác xuất hiện rõ trên báo cáo CIC (`X01`) nhưng khách hàng **không kê khai** trên bảng kê dư nợ (`F03`) hoặc bỏ sót trên BCTC cùng kỳ mà không có lý do tất toán hợp lệ. | Gắn cờ rủi ro trung thực thông tin theo `P01 · POL-EXP-004` (HARD); cộng đầy đủ nghĩa vụ gốc/lãi khoản nợ này vào dòng tiền trả nợ (`S8`), kiểm tra điều kiện escalate tại `P01 §7.4`. |
| `NOT_OBSERVABLE` | Thực thể liên quan hoặc loại nghĩa vụ ngoài hệ thống TCTD chưa có quyền tra cứu CIC/Core hoặc thiếu báo cáo đối chứng. | Ghi rõ phạm vi chưa quan sát được trong `debt_reconciliation` và `Credit Proposal` (Mục 7 & Mục 12); tuyệt đối không viết là "dư nợ bằng 0". |

---

## 4. Catalog Red Flags CIC & Exposure

| Mã | Dấu hiệu bất thường (Red Flag) | Nguồn kiểm tra trọng tâm | Hành động đề xuất của Analyst / Agent |
|---|---|---|---|
| **RF-EXP-01** | Đang có nợ nhóm 2 hoặc lịch sử phát sinh nợ nhóm 2 lặp lại nhiều lần trong 12 tháng gần nhất | `X01` (lịch sử 12 tháng), `X02`, `F04` | Nếu đang có nợ nhóm 2 → áp dụng `P01 · POL-CIC-001` (HARD, không đề xuất cấp mới trừ phương án cơ cấu được QLRR chấp thuận). Nếu đã về nhóm 1 → bóc tách số lần, số ngày quá hạn, đối chiếu `POL-CIC-003` (trình ngoại lệ nếu `≥ 2 lần` hoặc `> 30 ngày`). |
| **RF-EXP-02** | Đang có nợ xấu (nhóm 3–5) hoặc từng phát sinh nợ xấu trong vòng 36–60 tháng; hoặc có nợ cơ cấu lại thời hạn trả nợ | `X01` (lịch sử 36–60 tháng), `X03`, `L04_TT31_phan_loai_no` | Đang có nợ nhóm 3–5 hoặc trong 36 tháng → vi phạm KO (`P01 · POL-CIC-002, POL-CIC-004`). Nếu trong khoảng `> 36 đến 60 tháng` → kiểm tra điều kiện tất toán, TSBĐ và thẩm quyền HĐTD (`POL-CIC-005`). Nếu có nợ cơ cấu trong 24 tháng → gắn cảnh báo `POL-CIC-006`, kiểm tra áp lực dòng tiền thật. |
| **RF-EXP-03** | Phát hiện khoản vay trên CIC không được doanh nghiệp kê khai (`UNDISCLOSED_DEBT`) | `X01` vs `F03` & Thuyết minh `F01` | Kích hoạt `P01 · POL-EXP-004` và quy tắc escalate `P01 §7.4`; yêu cầu cung cấp hợp đồng tín dụng/lịch trả nợ của khoản vay ẩn để tính lại `Debt/EBITDA` và `DSCR`. |
| **RF-EXP-04** | Tổng dư nợ tăng đột biến tại nhiều TCTD trong thời gian ngắn (3–6 tháng gần nhất) không tương xứng với tốc độ tăng doanh thu | `X01` (biểu đồ biến động dư nợ 12 tháng), `F01` | Cảnh báo nguy cơ vay mới đảo nợ cũ hoặc mất thanh khoản cục bộ; kiểm tra sâu mục đích sử dụng vốn (`S7`) và sao kê luồng tiền giải ngân/trả nợ giữa các ngân hàng (`F04`). |
| **RF-EXP-05** | Quan hệ tín dụng dàn trải đồng thời tại nhiều TCTD (`> 5 TCTD`) | `X01`, `F03` | Ghi nhận cảnh báo phân tán `P01 · POL-CIC-009` (SOFT); kiểm tra tỷ lệ doanh số dòng tiền thực về tài khoản DemoBank và cấu trúc TSBĐ đang chia nhỏ ở các ngân hàng nào. |
| **RF-EXP-06** | Chi phí lãi vay trên KQKD (`TK 635`) quy đổi ra lãi suất bình quân cao bất thường so với tổng dư nợ `TK 341` và dư nợ CIC | `F01` (`TK 635` vs `TK 341` bình quân), `X01`, `F04` | Dấu hiệu có **nợ vay ẩn ngoài sổ sách / vay nóng lãi suất cao** hoặc rút vốn giữa kỳ rồi tất toán cuối kỳ (window dressing cuối năm); yêu cầu sổ chi tiết `TK 341`, `TK 635` và sao kê `F04` để kiểm tra. |
| **RF-EXP-07** | Người đại diện pháp luật, cổ đông chi phối hoặc doanh nghiệp khác trong nhóm liên quan đang có nợ xấu (nhóm 3–5) | `X01` của các bên trong `entity_map_at_T` | Đối chiếu `P01 · POL-CIC-007` (KO nếu là cổ đông chi phối/bên bảo lãnh; HARD nếu chỉ là đại diện không góp vốn) và `POL-CIC-008` (HARD với doanh nghiệp cùng nhóm — đánh giá rủi ro rút dòng tiền hỗ trợ chéo). |
| **RF-EXP-08** | Tổng mức cấp tín dụng sau đề xuất tiệm cận hoặc vượt trần giới hạn nội bộ / luật định, hoặc đòn bẩy nợ TCTD vượt 3 lần VCSH | Tổng hợp `Exposure` nhóm vs Vốn tự có DemoBank & VCSH khách hàng | Kiểm tra nghiêm ngặt Điều 136 `L02_Luat_TCTD_2024_extract` (`POL-LIM-001` — KO), trần nội bộ 8% / 12% (`POL-LIM-002` — HARD) và trần tổng dư nợ toàn hệ thống ≤ 3× VCSH (`POL-LIM-004` — HARD). Đề xuất giảm quy mô cấp hoặc trình đúng cấp HĐTD. |
