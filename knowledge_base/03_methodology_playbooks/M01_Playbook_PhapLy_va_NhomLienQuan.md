---
doc_id: M01_Playbook_PhapLy_va_NhomLienQuan
title: "Playbook Thẩm định Pháp lý Doanh nghiệp & Nhóm Khách hàng Liên quan"
authority_level: METHODOLOGY
pillar:
  - LEGAL
stages:
  - S2
  - S3
effective_date: "2026-01-01"
status: EFFECTIVE
related_docs:
  - L01_TT39_cho_vay
  - L02_Luat_TCTD_2024_extract
  - L03_Luat_DN_2020_extract
  - P01_DemoBank_Credit_Policy
---

# M01 — Playbook Thẩm định Pháp lý & Nhóm Liên quan (S2–S3)

> **Lưu ý thẩm quyền (`METHODOLOGY`):** Tài liệu này hướng dẫn *cách kiểm tra, đối chiếu chứng cứ và nhận diện dấu hiệu bất thường* ở bước thẩm định chủ thể pháp lý và nhóm liên quan. Playbook này **không tự đặt ngưỡng phê duyệt** và **không thay thế** văn bản pháp luật (`01_statutory_law`) hay chính sách nội bộ (`02_synthetic_policy`).

---

## 1. Checklist đối chiếu chéo hồ sơ pháp lý (ĐKKD ↔ Điều lệ ↔ Nghị quyết ↔ Đề nghị vay)

Khi thẩm định bước `S2`, Analyst / Agent phải tách biệt rõ hai câu hỏi độc lập:
1. **Thẩm quyền phê chuẩn giao dịch:** Cơ quan nào trong doanh nghiệp (Chủ sở hữu / HĐTV / HĐQT / ĐHĐCĐ) có quyền thông qua khoản vay và biện pháp bảo đảm này?
2. **Thẩm quyền đại diện ký kết:** Cá nhân nào có quyền nhân danh doanh nghiệp đặt bút ký Đơn đề nghị vay (`A01`), Hợp đồng tín dụng và Hợp đồng bảo đảm?

### 1.1. Bước 1 — Kiểm tra định danh pháp nhân & tình trạng hoạt động (`L01` ↔ `A01`/`A02`/`F01`/`X01`)

| Hạng mục kiểm tra | Nguồn gốc đối chiếu | Nguyên tắc kiểm tra & Xử lý sai lệch |
|---|---|---|
| **Tên pháp nhân & Mã số doanh nghiệp (MST)** | `L01` (bản mới nhất) ↔ `A01`, `A02`, `F01`, `X01`, `X02` | Phải khớp tuyệt đối MST và tên pháp nhân hiện hành. Nếu doanh nghiệp vừa đổi tên/chuyển đổi loại hình, phải có lịch sử thay đổi trên `L01` nối từ tên cũ trên BCTC/hợp đồng sang tên mới (`P01 · POL-DOC-002`). |
| **Phiên bản Giấy chứng nhận ĐKDN (`L01`)** | `L01` các lần thay đổi ↔ Cổng thông tin ĐKDN / KYC (`X03`) | Phải sử dụng bản thay đổi **gần nhất đang có hiệu lực**. Nếu chỉ có bản cũ hoặc ảnh chụp thiếu trang/mờ dấu → gán `SOURCE_UNFIT` (`P01 · POL-DOC-005`). |
| **Tình trạng pháp lý & thời gian hoạt động** | `L01`, `X03`, `F01` | Doanh nghiệp đang hoạt động hợp pháp, không trong trạng thái tạm ngừng kinh doanh, giải thể, phá sản hoặc bị cấm vận/AML (`L01_TT39_cho_vay` Điều 7; `P01 · POL-CUS-001, POL-CUS-006`). Kiểm tra mốc hoạt động thực tế tính từ thời điểm phát sinh doanh thu đầu tiên đối chiếu `P01 · POL-CUS-002`. |
| **Vốn điều lệ đăng ký vs Vốn thực góp** | `L01` ↔ `F01` (TK `411`), biên bản/sao kê góp vốn | **Không đồng nhất vốn điều lệ trên ĐKKD với vốn chủ sở hữu thực có.** Nếu `TK 411 < Vốn điều lệ trên L01` hoặc mới đăng ký tăng vốn trong vòng 6 tháng nhưng chưa có sao kê/chứng từ góp vốn thực tế → ghi nhận chênh lệch chưa góp đủ và áp dụng `P01 · POL-LEG-006`. |

### 1.2. Bước 2 — Kiểm tra người đại diện theo pháp luật & văn bản ủy quyền (`L01` ↔ `L02` ↔ `A01`)

1. **Trường hợp doanh nghiệp có 01 người đại diện theo pháp luật:**
   - Đối chiếu Họ tên, chức danh, số CCCD/Hộ chiếu còn hiệu lực của người đại diện trên `L01` với người ký trên `A01` và danh sách tra cứu CIC cá nhân (`X01`, tham chiếu `P01 · POL-CIC-007`).
2. **Trường hợp doanh nghiệp có từ 02 người đại diện theo pháp luật trở lên (`L03_Luat_DN_2020_extract` Điều 12):**
   - Đọc Điều lệ hiện hành (`L02`) để xác định việc phân chia phạm vi đại diện theo mảng công việc hoặc hạn mức giá trị giao dịch.
   - Chỉ khi Điều lệ **không quy định rõ** sự phân chia thẩm quyền thì mỗi người đại diện theo pháp luật mới được coi là đại diện đủ thẩm quyền trước bên thứ ba.
3. **Trường hợp người ký là người nhận ủy quyền (Phó Tổng Giám đốc, Giám đốc Tài chính, Giám đốc Chi nhánh...):**
   - Kiểm tra chuỗi ủy quyền hợp lệ (`P01 · POL-LEG-001, POL-DOC-004`): Người ký giấy ủy quyền phải là người đại diện theo pháp luật đương nhiệm tại ngày ký ủy quyền (hoặc ủy quyền lại chỉ khi văn bản gốc cho phép rõ).
   - Kiểm tra **4 giới hạn của giấy ủy quyền**: (a) Thời hạn hiệu lực bao phủ ngày ký hồ sơ vay; (b) Phạm vi công việc nêu rõ được ký hồ sơ vay vốn / nhận nợ / thế chấp tài sản tại TCTD (ủy quyền "điều hành sản xuất/ký hợp đồng mua bán hàng hóa" **không** mặc nhiên bao gồm thẩm quyền vay vốn ngân hàng); (c) Trần giá trị giao dịch được phép ký (nếu có); (d) Điều lệ (`L02`) không cấm ủy quyền giao dịch đó.

### 1.3. Bước 3 — Kiểm tra thẩm quyền phê chuẩn cấp quản trị & đối chiếu Nghị quyết (`L02` ↔ `L03` ↔ `A01`/`C01`)

- **Xác định đúng cấp có thẩm quyền ra Nghị quyết/Quyết định (`L03`):**
  - *Bước A:* Luôn ưu tiên đọc **Điều lệ hiện hành (`L02`)** trước vì Điều lệ có thể quy định tỷ lệ chặt hơn Luật Doanh nghiệp.
  - *Bước B:* Đối chiếu quy định pháp luật và chính sách theo loại hình doanh nghiệp:
    - **Công ty TNHH 2 thành viên trở lên:** HĐTV thông qua hợp đồng vay, bán tài sản có giá trị **≥ 50% tổng giá trị tài sản** ghi trong BCTC công bố gần nhất hoặc tỷ lệ nhỏ hơn tại Điều lệ (`L03_Luat_DN_2020_extract` Điều 55 khoản 2 điểm d); mọi giao dịch với người có liên quan phải được HĐTV chấp thuận và loại trừ phiếu biểu quyết của thành viên có liên quan (`L03_Luat_DN_2020_extract` Điều 67).
    - **Công ty cổ phần / Công ty TNHH 1 thành viên:** Đối chiếu Điều lệ (`L02`) và ngưỡng kiểm soát tại `P01 · POL-LEG-002` (ngưỡng tham chiếu **≥ 35% tổng tài sản** đối với CTCP để phân định thẩm quyền HĐQT/ĐHĐCĐ) và `P01 · POL-LEG-003` đối với giao dịch có bên liên quan. *(Lưu ý tra cứu KB: Bản trích lọc `L03_Luat_DN_2020_extract` chỉ bao gồm đến Điều 113; khi thẩm định CTCP, Agent bắt buộc kiểm tra trực tiếp Điều lệ `L02` kết hợp `P01 · POL-LEG-002, POL-LEG-003`; nếu phát sinh tranh chấp điều khoản Điều lệ phức tạp vượt phạm vi P01 → gắn nhãn `RULE_UNVERIFIED` và kiến nghị tham vấn bộ phận Pháp chế/Legal).*
  - *Bước C:* Kiểm tra tính hợp thức của Biên bản họp & Nghị quyết: đủ tỷ lệ dự họp, đủ tỷ lệ biểu quyết tán thành (sau khi loại phiếu có lợi ích liên quan nếu có), chữ ký chủ tọa/thư ký và con dấu.

- **Bảng đối chiếu 6 yếu tố bắt buộc giữa Nghị quyết (`L03`) và Đơn đề nghị (`A01`/`A02`):**

| Trường đối chiếu | Trên Đơn đề nghị (`A01` / `A02`) | Trên Nghị quyết (`L03`) | Điều kiện đạt (`P01 · POL-DOC-003`) |
|---|---|---|---|
| **1. Tổ chức tín dụng cấp vốn** | DemoBank | Ghi rõ DemoBank hoặc "các tổ chức tín dụng" | Không được ghi cố định tên một ngân hàng khác ngoài DemoBank. |
| **2. Số tiền / Hạn mức** | Số tiền xin vay $X$ | Số tiền phê chuẩn $Y$ | Bắt buộc $Y \ge X$. Nếu khách hàng nâng đề nghị làm $X > Y$ → yêu cầu Nghị quyết bổ sung. |
| **3. Hình thức & Loại tiền** | Vay từng lần / HMTD / Bảo lãnh / L/C | Hình thức được thông qua | Phải bao phủ đúng nghiệp vụ đề nghị (ví dụ: Nghị quyết chỉ ghi "vay vốn" chưa chắc bao phủ "phát hành bảo lãnh" nếu Điều lệ tách riêng). |
| **4. Thời hạn vay tối đa** | Kỳ hạn $M$ tháng/năm | Kỳ hạn phê duyệt (nếu ghi) | Nếu Nghị quyết chốt trần thời hạn thì đề nghị không được vượt trần đó. |
| **5. Mục đích sử dụng vốn** | Mục đích cụ thể trên `A01` | Mục đích phê chuẩn trên `L03` | Nhất quán về bản chất kinh tế (không được lệch giữa bổ sung VLĐ và đầu tư dự án). |
| **6. Tài sản bảo đảm (`C01`)** | Danh mục TSBĐ dự kiến | Danh mục tài sản đưa vào thế chấp/cầm cố | Phải mô tả đúng tài sản (số GCN, biển số, hợp đồng...). Nếu TSBĐ thuộc doanh nghiệp thứ ba → doanh nghiệp chủ tài sản đó cũng phải có Nghị quyết bảo đảm hợp lệ (`P02 · POL-CLG-004, POL-CLG-005`). |

---

## 2. Quy trình vẽ sơ đồ nhóm công ty (`entity_map_at_T`) & kiểm tra bên liên quan (S3)

### 2.1. Mục đích & phạm vi bắt buộc
- Lập bản đồ thực thể tại đúng ngày thẩm định `T` (`entity_map_at_T`) nhằm:
  1. Kiểm tra điều kiện cấm hoặc hạn chế cấp tín dụng (`L02_Luat_TCTD_2024_extract` Điều 134, Điều 135; `P01 · POL-CUS-007, POL-CUS-008`).
  2. Tổng hợp dư nợ nhóm khách hàng liên quan để so giới hạn cấp tín dụng (`L02_Luat_TCTD_2024_extract` Điều 4 khoản 24 & Điều 136; `P01 · POL-LEG-007, POL-LIM-001, POL-LIM-002`).
  3. Nhận diện giao dịch mua bán nội bộ, dòng tiền lòng vòng và rủi ro nợ xấu lây lan trong nhóm (`P01 · POL-CIC-008, POL-FIN-003, POL-PUR-003`).

### 2.2. Quy trình 4 bước xác lập `entity_map_at_T`

1. **Bước 1 — Thu thập danh sách thực thể từ đa nguồn:**
   - Nguồn tự khai: Danh sách cổ đông/thành viên góp vốn ≥ 5%, công ty mẹ/con/liên kết (`L05`).
   - Nguồn pháp lý: `L01` (danh sách thành viên góp vốn công ty TNHH / cổ đông sáng lập / chủ sở hữu), Điều lệ & Sổ đăng ký cổ đông (`L02`), Nghị quyết mua/bán vốn góp.
   - Nguồn tài chính: Thuyết minh BCTC (`F01`) tại các mục *Đầu tư tài chính dài hạn* (`TK 221, 222, 228`), *Vốn góp của chủ sở hữu* (`TK 411`) và *Nghiệp vụ và số dư với các bên liên quan*.
   - Nguồn hệ thống ngân hàng: Dữ liệu nhóm khách hàng liên quan đã ghi nhận trên Core/LOS (`X02`, `X03`) và thông tin người đại diện/cổ đông trên CIC (`X01`).
2. **Bước 2 — Chốt hiệu lực quan hệ tại thời điểm thẩm định `T`:**
   - Kiểm tra các sự kiện chuyển nhượng cổ phần, thoái vốn công ty con hoặc thay đổi người quản lý phát sinh **giữa ngày khóa sổ BCTC và ngày thẩm định `T`**.
   - Nếu công ty con đã hoàn tất chuyển nhượng hợp pháp trước ngày `T` (có hợp đồng chuyển nhượng, chứng từ thanh toán, cập nhật ĐKKD/sổ cổ đông), ghi nhận đã thoát quan hệ sở hữu nhưng vẫn phải kiểm tra xem **nghĩa vụ bảo lãnh cũ hoặc công nợ thương mại tồn đọng** với bên vay đã chấm dứt chưa.
3. **Bước 3 — Phân loại bản chất quan hệ theo Luật TCTD 2024:**
   - Tách rõ các nhóm: (a) Công ty mẹ – công ty con (sở hữu trực tiếp/gián tiếp > 50% vốn điều lệ/cổ phần có quyền biểu quyết hoặc quyền chi phối bổ nhiệm nhân sự/điều lệ); (b) Công ty liên kết; (c) Pháp nhân cùng chịu sự kiểm soát của một cá nhân/tổ chức (Sister companies); (d) Cá nhân là người quản lý, người đại diện theo pháp luật, cổ đông/thành viên chi phối và người thân thích thuộc diện người có liên quan theo `L02_Luat_TCTD_2024_extract` Điều 4 khoản 24; (e) Bên thứ ba đứng ra bảo lãnh/thế chấp tài sản.
4. **Bước 4 — Gắn nhãn độ tin cậy & chống suy diễn thiếu căn cứ:**
   - **Nguyên tắc cứng:** Tuyệt đối **không** tự kết luận hai doanh nghiệp là "người có liên quan theo luật" chỉ vì gần giống tên thương hiệu, dùng chung địa chỉ tòa nhà, chung số điện thoại lễ tân hoặc là đối tác mua bán lớn. Các dấu hiệu này chỉ được ghi nhận là *dấu hiệu nghi vấn bên liên quan ẩn (`hidden related-party signal`)* để yêu cầu RM/khách hàng giải trình và tra cứu chéo ĐKKD/cổ đông.
   - Quan hệ chỉ mới xuất hiện trên sơ đồ tự khai `L05` mà chưa có ĐKKD/sổ cổ đông/thuyết minh kiểm toán đối chứng phải gắn trạng thái `SINGLE_SOURCE_UNVERIFIED`.

### 2.3. Mẫu bảng chuẩn `entity_map_at_T`

| Thực thể (Tên pháp nhân / Cá nhân) | Định danh (MST / CCCD / CIF) | Vai trò & Loại quan hệ với Bên vay | Tỷ lệ sở hữu / Cơ chế kiểm soát | Hiệu lực quan hệ (Từ — Đến) | Chứng cứ xác minh (Locator) | Trạng thái & Hành động tiếp theo |
|---|---|---|---|---|---|---|
| Công ty CP X (Bên vay) | MST: ... | Chủ thể vay vốn | — | Đang hoạt động | `L01` (thay đổi lần 5) | Đưa vào tra cứu `S4` (CIC + Core) |
| Ông Nguyễn Văn A | CCCD: ... | Chủ tịch HĐQT kiêm Đại diện PL; cổ đông chi phối | Sở hữu trực tiếp 65% VĐL | 2020 — Hiện tại | `L01`, Sổ cổ đông `L02`, Thuyết minh `F01` | Đã xác minh; bắt buộc tra CIC cá nhân (`POL-CIC-007`) |
| Công ty TNHH Y | MST: ... | Công ty con | Công ty X sở hữu 80% VĐL | 2022 — Hiện tại | Thuyết minh `F01` (trang 18), `L01` của Y | Đã xác minh; cộng gộp nhóm liên quan tại `S4`/`S10` |
| Công ty CP Z | MST: ... | Công ty cũ trong nhóm (đã thoái vốn) | Giảm từ 60% xuống 0% ngày ... | Thoái vốn trước ngày `T` | Nghị quyết thoái vốn, ĐKKD mới của Z | Kiểm tra còn bảo lãnh chéo hoặc phải thu tồn đọng không |

---

## 3. Kiểm tra giấy phép & điều kiện hoạt động ngành nghề có điều kiện

Áp dụng khi khách hàng hoạt động trong ngành nghề đầu tư kinh doanh có điều kiện hoặc phương án vay đòi hỏi giấy phép chuyên ngành (`L04`, `B04`, `B05`):

1. **Bước 1 — Đối chiếu khẩu vị ngành:** Tra phân loại ngành của khoản vay theo `P01 §7.1` (*Khuyến khích / Thận trọng / Hạn chế / Cấm*). Nếu rơi vào ngành *Cấm* hoặc *Hạn chế* cấp mới → dừng/báo cáo theo quy tắc `P01 §7.1`. Nếu rơi vào ngành *Thận trọng* (BĐS, xây lắp, thép, VLXD, vận tải biển, thủy sản, dệt may, khai khoáng) → kích hoạt các yêu cầu siết chặt về đòn bẩy, TSBĐ và thẩm quyền phê duyệt ngay từ đầu.
2. **Bước 2 — Kiểm tra 4 chiều của giấy phép chuyên ngành (`L04`):**
   - **Đúng chủ thể:** Giấy phép phải cấp cho chính pháp nhân vay vốn (không dùng giấy phép của công ty mẹ hoặc công ty liên kết để hợp thức hóa hoạt động của bên vay, trừ khi pháp luật chuyên ngành cho phép rõ trong mô hình liên danh hợp lệ).
   - **Đúng phạm vi & địa điểm:** Loại hình sản phẩm, công suất, hạng năng lực (ví dụ: chứng chỉ năng lực xây dựng hạng I/II, tiêu chuẩn GMP/GDP/GPP ngành dược, giấy phép khai thác mỏ) và địa điểm nhà xưởng/dự án trên giấy phép phải bao phủ đúng phương án/hợp đồng đang xin tài trợ (`B02`–`B05`).
   - **Đủ thời hạn hiệu lực (`P01 · POL-LEG-004`):** Thời hạn còn lại của giấy phép phải `≥ thời hạn khoản vay`. Nếu giấy phép có chu kỳ cấp lại ngắn hơn thời hạn vay trung dài hạn (ví dụ giấy phép đủ điều kiện PCCC/môi trường định kỳ), phải kiểm tra lịch sử tuân thủ và đưa điều kiện cam kết gia hạn liên tục vào Covenants (`S10`/`S11`).
   - **Pháp lý môi trường – xã hội (`P01 · POL-ESG-001, POL-ESG-002`):** Với dự án đầu tư/nhà máy sản xuất thuộc diện phải có ĐTM hoặc Giấy phép môi trường, kiểm tra Quyết định phê duyệt ĐTM trước giải ngân và lịch sử xử phạt vi phạm môi trường/lao động trong 24 tháng gần nhất.

---

## 4. Catalog Red Flags Pháp lý & Sở hữu

| Mã | Dấu hiệu bất thường (Red Flag) | Chứng cứ cần đối chiếu | Hành động đề xuất của Analyst / Agent |
|---|---|---|---|
| **RF-LEG-01** | Lệch hạn mức, loại hình cấp tín dụng, mục đích vay hoặc danh mục TSBĐ giữa Nghị quyết và Đơn đề nghị vay | `L03` vs `A01` / `A02` / `C01` | Tạm dừng trình duyệt (`PENDING_DOCUMENT`), yêu cầu bổ sung Nghị quyết mới/sửa đổi bao phủ trọn đề nghị hiện hành (`P01 · POL-DOC-003`). |
| **RF-LEG-02** | Người ký không có thẩm quyền đại diện, giấy ủy quyền hết hạn, vượt trần giá trị hoặc không bao gồm nghiệp vụ vay/bảo đảm | `L01`, `L02` vs `A01`, hợp đồng dự thảo | Không chấp nhận hồ sơ ký sai thẩm quyền (`P01 · POL-LEG-001`, KO/HARD); yêu cầu người đại diện hợp pháp ký lại hoặc bổ sung ủy quyền đúng chuẩn trước khi trình (`POL-DOC-004`). |
| **RF-LEG-03** | Giấy phép ngành nghề có điều kiện hết hạn, sắp hết hạn trước khi khoản vay đáo hạn hoặc không bao phủ địa điểm/sản phẩm tài trợ | `L04` vs `B02` / `B03` / `B04` / `B05` | Nếu thiếu giấy phép bắt buộc cho hoạt động đang vay → yêu cầu bổ sung (`PENDING_DOCUMENT`). Nếu hiệu lực ngắn hơn kỳ hạn vay → áp dụng `P01 · POL-LEG-004`, đặt điều kiện gia hạn/trình ngoại lệ có kiểm soát. |
| **RF-LEG-04** | Thay đổi người đại diện pháp luật hoặc chủ sở hữu chi phối (`≥ 51%`) ngay trước thời điểm xin vay (trong vòng 6 tháng) | `L01` các lần thay đổi, `L02`, `X01` | Ghi nhận cảnh báo `P01 · POL-LEG-005` (SOFT); phỏng vấn làm rõ lý do chuyển giao, năng lực vận hành của chủ mới và tra cứu đầy đủ CIC của cả chủ sở hữu chi phối/đại diện mới. |
| **RF-LEG-05** | Tăng vốn điều lệ đột biến ngay trước khi vay nhưng không có sao kê góp vốn qua ngân hàng, hoặc tiền mặt tồn quỹ (`TK 111`) / phải thu khác (`TK 138`) tăng tương ứng | `L01`, `F01` (`TK 111, 138, 411`), `F04` | Nhận diện rủi ro **tăng vốn ảo**; yêu cầu sao kê/chứng từ góp vốn thực tế. Không tính phần vốn tăng chưa có chứng từ vào vốn tự có đối ứng (`P01 · POL-LEG-006`). |
| **RF-LEG-06** | Giao dịch bảo đảm của bên thứ ba hoặc hợp đồng đầu vào/đầu ra với bên liên quan nhưng thiếu Nghị quyết chấp thuận giao dịch người có liên quan (hoặc bên liên quan vẫn tham gia biểu quyết) | `L02`, `L03`, `L05`, `B02`, `C01` | Cảnh báo nguy cơ hợp đồng vô hiệu theo `L03_Luat_DN_2020_extract` Điều 67 và `P01 · POL-LEG-003` / `P02 · POL-CLG-005`; yêu cầu họp và ban hành lại Nghị quyết đúng thủ tục biểu quyết. |
| **RF-LEG-07** | Đối tác mua/bán lớn hoặc bên nhận giải ngân có dấu hiệu "bên liên quan ẩn" (trùng địa chỉ, cùng cổ đông cũ vừa thoái vốn, nhân sự chủ chốt đứng tên hộ) nhưng không kê khai trong `L05` | `L05`, `B02`, `F03`, `F04`, tra cứu ĐKKD đối tác | Mở rộng kiểm tra độc lập thông tin ĐKKD của đối tác; chất vấn RM/khách hàng về quan hệ kinh tế thực chất và kiểm tra giá giao dịch/luồng hàng thật (`P01 · POL-PUR-003`). |
| **RF-LEG-08** | Xuất hiện cá nhân/tổ chức trong nhóm sở hữu có liên hệ với người quản lý, người thẩm định/phê duyệt hoặc cổ đông lớn của chính TCTD cấp vốn | `L05`, `L01`, dữ liệu nội bộ `X03` | Đối chiếu ngay Điều 134 (cấm cấp tín dụng — KO) và Điều 135 (hạn chế cấp tín dụng, cấm cấp không TSBĐ — HARD) của `L02_Luat_TCTD_2024_extract` và `P01 · POL-CUS-007, POL-CUS-008, POL-UNS-003`. |
