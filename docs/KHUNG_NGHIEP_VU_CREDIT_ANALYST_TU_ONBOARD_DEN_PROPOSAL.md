# KHUNG NGHIỆP VỤ — Hành trình Credit Analyst từ hồ sơ onboard đến Credit Proposal

**Phiên bản:** 1.0 · 22/09/2026  
**Đối tượng:** Thẩm định tín dụng khách hàng doanh nghiệp tại ngân hàng thương mại Việt Nam.  
**Chức năng của file:** mô tả *end user làm gì, cần đọc gì, hỏi ai, tra hệ thống nào, hình thành nhận định và tờ trình ra sao* khi xử lý **một hồ sơ tín dụng hoàn chỉnh**. Đây là khung nghiệp vụ để thiết kế case data, UI, investigation và đánh giá sản phẩm; **không phải** SOP chính thức của BIDV, VPBank, Techcombank, và **không phải** cam kết rằng MVP của dự án tự động hóa toàn bộ các bước.

> **Điểm bắt đầu của analyst trong dự án:** RM đã tiếp nhận khách hàng, tạo application trong LOS và hoàn thành sàng lọc tối thiểu; application được giao cho analyst. Phần RM ở trước điểm này vẫn được mô tả để biết hồ sơ ra đời thế nào. Sản phẩm investigation của dự án hỗ trợ analyst đọc/đối chiếu evidence, còn lập tờ trình, phê duyệt, giải ngân là trách nhiệm của các bên trong quy trình tín dụng. [P1, P2]

## 1. Cách đọc và mức độ chắc chắn

| Ký hiệu | Ý nghĩa | Ví dụ |
|---|---|---|
| **[C] Công khai** | Nhóm giấy tờ/sản phẩm được ngân hàng mô tả công khai. | BIDV nêu hồ sơ pháp lý, tài chính, phương án, TSBĐ nếu có; hồ sơ dự án và ngành có phần bổ sung. |
| **[Q] Khung quy trình** | Bước nghiệp vụ được tổng hợp từ các file quy trình đã cung cấp, không đồng nhất với SOP riêng của từng ngân hàng. | Thẩm định pháp lý → CIC → tài chính → phương án → tờ trình. |
| **[D] Thiết kế dự án** | Giả định/định hướng của sản phẩm Banking Evidence Investigation Agent. | LOS application → workspace; DMS/ECM là nơi giữ hồ sơ chính thức; agent chỉ đọc. |
| **[T] Tùy trường hợp** | Phụ thuộc sản phẩm vay, quy mô, ngành, TSBĐ, quy định nội bộ và chứng cứ thực có. | Hồ sơ đầu tư dự án, giấy phép ngành dược, chứng thư định giá. |

**Quy tắc quan trọng:** Điều 9 Thông tư 39 là nguyên tắc khách hàng cung cấp tài liệu/dữ liệu chứng minh điều kiện vay, **không phải danh mục cố định bắt buộc mọi doanh nghiệp nộp cùng một bộ file**. Các bài viết ngân hàng là hướng dẫn công khai ở phía khách hàng; không chứng minh cách một đơn vị thẩm định nội bộ phân quyền, chấm điểm hay quyết định. Không lấy các tỷ số minh họa trong file tổng hợp quy trình (ví dụ DSCR, LTV, tỷ lệ sao kê) làm ngưỡng luật hoặc policy của mọi ngân hàng. Điều kiện, giới hạn, ngoại lệ và phiên bản văn bản áp dụng phải được kiểm tra theo ngày thẩm định. [B1–B3, Q1, L1]

## 2. Dòng công việc và bàn giao

| Mốc | Ai chủ trì | Đầu vào/việc chuyển giao | Đầu ra để chuyển bước |
|---|---|---|---|
| **S0. Tiếp xúc và sàng lọc sơ bộ** | RM | Nhu cầu vay, khách hàng, sản phẩm, khả năng cung cấp hồ sơ. | Có/không mở application; danh mục tài liệu cần yêu cầu. |
| **S1. Hồ sơ onboard và bàn giao** | RM → Analyst | Application trong LOS; hồ sơ khách hàng trong DMS/ECM; lịch sử quan hệ sẵn có. | Case inventory, danh sách thiếu/trùng/sai kỳ, câu hỏi phải làm rõ. |
| **S2–S4. Xác minh chủ thể và nghĩa vụ tín dụng** | Analyst; Legal/Compliance khi cần | Pháp lý, quản trị, sở hữu; CIC, core banking, LOS history. | Pháp nhân/thẩm quyền; các bên liên quan; nghĩa vụ tín dụng tại một mốc thời gian. |
| **S5–S8. Thẩm định hoạt động, số liệu, khoản vay, nguồn trả nợ** | Analyst; RM hỗ trợ xác minh | BCTC, thuế, sổ sách, giao dịch, hợp đồng, phương án, khảo sát. | Nhận định business/financial, nhu cầu vốn và khả năng trả nợ kèm giả định. |
| **S9–S10. TSBĐ và tổng hợp rủi ro** | Valuation/Legal/Risk cung cấp đầu vào; Analyst tổng hợp | Hồ sơ TSBĐ, kết quả định giá, rating, policy, giới hạn. | Điều kiện bảo đảm; các điểm còn treo; phương án kiểm soát rủi ro. |
| **S11. Lập Credit Proposal** | Analyst (hoặc phối hợp RM theo mô hình ngân hàng) | Tất cả kết quả đã kiểm tra + gap log. | Tờ trình có kiến nghị, điều kiện, phụ lục và đường dẫn chứng cứ. |
| **S12. Phản biện và trình duyệt** | Independent reviewer → cấp có thẩm quyền | Tờ trình, hồ sơ gốc, câu hỏi phản biện. | Yêu cầu bổ sung/sửa tờ trình hoặc quyết định theo thẩm quyền. |

Vòng lặp thực tế là **thiếu/mâu thuẫn → yêu cầu đúng chứng từ hoặc giải thích → kiểm lại → sửa nhận định/proposal**. Không đánh dấu “đã đủ hồ sơ” chỉ vì đủ tên file; nội dung, thời điểm và thẩm quyền của file cũng phải phù hợp. [Q1, P1]

## 3. Bộ hồ sơ tại thời điểm onboard: cái gì có sẵn, cái gì chỉ xuất hiện sau

**Quy ước trạng thái trong bảng:** `CORE` = thường cần để bắt đầu đánh giá loại khoản vay tương ứng, vẫn phải đối chiếu yêu cầu từng ngân hàng; `IF` = chỉ lấy khi điều kiện phát sinh; `SUPPLEMENT` = chứng cứ cần yêu cầu thêm khi khoản mục/câu hỏi chưa rõ. Một file có thể phục vụ nhiều câu hỏi; lưu **một bản gốc** và tham chiếu tới nó ở nhiều nơi.

| Mã/nhóm file hoặc dữ liệu | Nguồn và thời điểm | Mức | Analyst lấy thông tin gì; đối chiếu với gì |
|---|---|---|---|
| **A01 — Đơn đề nghị vay/cấp hạn mức**: số tiền, loại facility, kỳ hạn, mục đích, phương thức trả nợ | Khách hàng → RM → LOS/DMS | CORE | Xác định *khách hàng đang đề nghị gì*; so với phương án vốn, nghị quyết và sản phẩm thực tế. |
| **A02 — Application/case record**: ID hồ sơ, đơn vị xử lý, RM, ngày, sản phẩm, phiên bản đề xuất | RM/LOS; không phải file khách hàng nộp | CORE | Neo toàn bộ hồ sơ vào đúng case; đối chiếu các lần chỉnh hạn mức và hồ sơ trước. |
| **L01 — Đăng ký doanh nghiệp/đầu tư, các lần thay đổi** | Khách hàng/DMS; tra nguồn đăng ký được cấp quyền | CORE | Tên/MST, tình trạng, đại diện, vốn, ngành; phân biệt bản cũ và bản còn hiệu lực. |
| **L02 — Điều lệ; quyết định bổ nhiệm/ủy quyền; CCCD hoặc giấy tờ định danh người ký** | Khách hàng/DMS | CORE theo giao dịch | Xem ai có quyền đại diện/ký, phạm vi và thời hạn ủy quyền. |
| **L03 — Nghị quyết/biên bản của cấp có thẩm quyền về vay và bảo đảm** | Khách hàng/DMS | CORE theo cấu trúc doanh nghiệp | Đối chiếu hạn mức, bên vay/bên bảo đảm, tài sản, người được ủy quyền với đề nghị. |
| **L04 — Giấy phép/điều kiện hoạt động ngành** | Khách hàng/DMS hoặc nguồn có thẩm quyền | IF | Kiểm phạm vi, hiệu lực, địa điểm/loại hoạt động; đặc biệt ở ngành có điều kiện. |
| **L05 — Danh sách công ty mẹ/con/liên kết, sơ đồ nhóm; nghị quyết/chứng cứ thay đổi sở hữu** | Khách hàng + BCTC/annual report/registry | SUPPLEMENT; có thể trọng yếu | Xác định đúng pháp nhân, loại quan hệ và thời gian hiệu lực; không coi sơ đồ tự khai là xác nhận cuối. |
| **F01 — BCTC gần nhất và kỳ so sánh**: bảng cân đối, KQKD, lưu chuyển tiền, thuyết minh, ý kiến kiểm toán nếu có | Khách hàng/DMS | CORE | Chọn đúng **pháp nhân, hợp nhất hay riêng, năm/kỳ, đơn vị tiền, phiên bản**; tái lập số tài chính. |
| **F02 — Tờ khai/quyết toán thuế, báo cáo thuế liên quan** | Khách hàng/DMS hoặc dữ liệu thuế được cấp quyền | CORE/SUPPLEMENT theo kỳ | Đối chiếu doanh thu/lợi nhuận/đầu vào; chênh lệch cần giải thích theo cơ sở kế toán và kỳ, không tự coi là gian lận. |
| **F03 — Sổ chi tiết phải thu, phải trả, tồn kho, vay nợ, sổ cái hoặc bảng kê tài khoản** | Khách hàng/DMS | SUPPLEMENT khi cần bóc tách | Kiểm aging, bên đối ứng, khoản bất thường, tài sản chậm luân chuyển, lịch trả nợ. |
| **F04 — Sao kê tài khoản, dữ liệu giao dịch tại ngân hàng và/hoặc ngân hàng khác khi được cung cấp/hợp lệ** | Khách hàng; bank statement/core banking theo quyền | SUPPLEMENT | Kiểm luồng thu/chi, đối tác và thời gian; không đánh đồng mọi credit vào tài khoản với doanh thu. |
| **B01 — Hồ sơ giới thiệu doanh nghiệp, sản phẩm, cơ sở hoạt động, khách hàng/nhà cung cấp chính** | Khách hàng; website/công bố; biên bản khảo sát | CORE ở mức mô tả; sâu hơn theo case | Xây mô hình tạo doanh thu và chu kỳ kinh doanh, phụ thuộc khách hàng/nhà cung cấp. |
| **B02 — Hợp đồng mua/bán, PO, hóa đơn, chứng từ giao hàng/biên bản nghiệm thu** | Khách hàng/DMS | CORE/SUPPLEMENT tùy mục đích | Chứng minh giao dịch/phương án; đối chiếu bên ký, số tiền, thời hạn, tiến độ, điều kiện thanh toán. |
| **B03 — Kế hoạch kinh doanh/dự toán nhu cầu vốn/dòng tiền/trả nợ** | Khách hàng/DMS | CORE | Tách dữ kiện đã có với giả định dự báo; tính nhu cầu tài trợ và đường đi tiền trả nợ. |
| **B04 — Hồ sơ đầu tư dự án/TSCĐ**: quyết định đầu tư, phê duyệt, tiến độ, tổng mức, hợp đồng mua sắm/thi công | Khách hàng/DMS | IF — trung/dài hạn | Kiểm tính sẵn sàng, vốn tự có, tiến độ chi và thời điểm tạo dòng tiền. BIDV nêu riêng nhóm này. |
| **B05 — Hồ sơ theo ngành**: hợp đồng thi công + năng lực thi công; giấy phép dược; hợp đồng cung ứng thiết bị điện... | Khách hàng/DMS | IF — ngành/sản phẩm | Kiểm doanh nghiệp có năng lực thực hiện giao dịch được tài trợ; BIDV nêu các ví dụ ngành, không áp dụng đồng loạt. |
| **C01 — Hồ sơ tài sản bảo đảm/quyền sở hữu của bên bảo đảm** | Khách hàng/DMS | IF — khoản vay có TSBĐ | Xác định đối tượng, chủ sở hữu, ràng buộc hiện có, quyền định đoạt; chuyển Legal/Valuation khi cần. |
| **C02 — Chứng thư/kết quả định giá, tra đăng ký bảo đảm, bảo hiểm tài sản, hợp đồng bảo đảm** | Bộ phận định giá/Legal/hệ thống có quyền; có thể phát sinh **sau onboard** | IF | So giá trị được chấp nhận, hiệu lực định giá, quyền ưu tiên, điều kiện ký/đăng ký; không lấy giá khách hàng tự nêu làm lending value. |
| **X01 — CIC**: danh tính, quan hệ tín dụng, dư nợ, trạng thái/lịch sử | Analyst tra có quyền; **không phải file doanh nghiệp tự nộp thay thế** | CORE theo policy | Đối chiếu kê khai, cùng ngày hiệu lực, đúng pháp nhân; đọc phạm vi dữ liệu thay vì xem số tổng là toàn bộ exposure. |
| **X02 — Core banking/T24 hoặc hệ tương đương, hạn mức/facility/bảo lãnh nội bộ** | Analyst tra có quyền | CORE nếu quan hệ sẵn có | Xem dư nợ/hạn mức đang dùng, cam kết, khoản bảo lãnh; tránh cộng cùng facility hai lần. |
| **X03 — LOS history, hồ sơ tín dụng cũ, covenant/vi phạm, rating, KYC/AML** | Analyst/nhóm chức năng tra có quyền | IF/CORE theo case | Xem lý do chênh lệch theo thời gian, hành vi trả nợ, cảnh báo và điều kiện phê duyệt trước. |
| **X04 — Biên bản khảo sát thực địa/phỏng vấn, xác minh đối tác và ý kiến chuyên trách** | RM/Analyst/Legal/Valuation/Risk tạo **sau onboard** | IF theo rủi ro | Xác nhận hoạt động thực tế, năng lực, tài sản/tiến độ; ghi rõ ai chứng kiến và ngày khảo sát. |

**Ranh giới dữ liệu:** Bài viết Techcombank/VPBank nêu các nhóm giấy tờ phổ biến; BIDV bổ sung phân nhánh theo ngắn hạn, dự án/TSCĐ và ngành. Danh mục X01–X04 cùng nhiều mục SUPPLEMENT là **work product hoặc nguồn tra cứu của ngân hàng trong quá trình thẩm định**, không phải yêu cầu khách hàng phải nộp một lượt. [B1–B3, Q1]

### 3.1. Bốn dạng hồ sơ để không hiểu nhầm “đầy đủ”

| Dạng | Bộ lõi | Phần thay đổi theo case |
|---|---|---|
| Vốn lưu động theo món | Đơn vay, pháp lý, BCTC, giao dịch cần tài trợ, phương án trả nợ. | Hợp đồng/PO/hóa đơn của món cụ thể, sao kê, công nợ, TSBĐ nếu có. |
| Hạn mức vốn lưu động/thấu chi | Đề nghị hạn mức, hoạt động thường xuyên, lịch sử tài chính, chu kỳ vốn lưu động. | Bảng luân chuyển hàng, hạn mức hiện có, kiểm soát từng lần sử dụng. |
| Đầu tư TSCĐ/dự án | Bộ lõi + hồ sơ dự án/đầu tư + dự báo dòng tiền. | Pháp lý dự án, phê duyệt, vốn tự có, tiến độ, hợp đồng mua sắm/thi công, tài sản hình thành. |
| Ngành/sản phẩm đặc thù | Bộ lõi của loại vay tương ứng. | Giấy phép, hợp đồng, chứng chỉ, năng lực thực hiện có liên quan đến ngành. |

## 4. Hệ thống analyst gặp và vai trò của từng nguồn

| Nơi làm việc / nguồn | Câu hỏi dùng nó để trả lời | Giới hạn cần nhớ |
|---|---|---|
| **LOS/CLOS** | Hồ sơ nào được giao? Đề nghị khoản vay, thay đổi đề nghị, lịch sử phê duyệt, người phụ trách? | Application/đề nghị không tự xác nhận khoản vay đã giải ngân hoặc dư nợ hiện hành. |
| **DMS/ECM/S1** | File gốc, bản sửa, trang chứng cứ, văn bản khách hàng đã nộp? | Một file có mặt không có nghĩa thông tin trong file đã được kiểm chứng. Trong kiến trúc dự án đây là source of record cho tài liệu chính thức. |
| **CIC** | Quan hệ tín dụng tại các TCTD, trạng thái và lịch sử theo dữ liệu trả về? | Có độ trễ và định nghĩa phạm vi; ghép đúng mã pháp nhân, thời điểm và loại exposure. |
| **Core banking / T24 analogue** | Khoản vay, facility, bảo lãnh và giao dịch **tại ngân hàng mình**? | Không dùng số dư nội bộ đại diện cho mọi ngân hàng. |
| **Registry/cổng thông tin doanh nghiệp có quyền** | Pháp nhân tồn tại, đại diện và thay đổi đăng ký? | Thông tin đăng ký có thể không đủ để xác định mọi quan hệ sở hữu/UBO. |
| **Sao kê/transaction system** | Dòng tiền thực thu/chi và lịch trả nợ? | Phân loại thu hộ, chuyển nội bộ, ứng trước, thu hồi nợ trước khi coi là doanh thu. |
| **KYC/AML, rating, policy/rule base, hệ thống TSBĐ** | Trạng thái kiểm soát tuân thủ, xếp hạng, điều kiện nội bộ, tài sản? | Đây là các **loại hệ thống tham chiếu**, không khẳng định BIDV/VPBank/Techcombank đặt cùng tên hoặc cấp cùng quyền cho analyst. |
| **Domain Knowledge** (luật, thông tư, policy được phép sử dụng) | Quy định nào và phiên bản nào áp dụng cho câu hỏi tại ngày xét? | Phân biệt nguồn luật với tài liệu giải thích và với thông lệ; thiếu policy nội bộ thì không tự chế ngưỡng. |

Một case phải giữ tách `case_id`, `application_id`, `bank_cif`, MST/mã doanh nghiệp, định danh CIC và customer ID ở core. Ghép sai ID sẽ kéo nhầm hồ sơ hoặc dư nợ. Tất cả tra cứu theo quyền hiện có; nguồn ngoài quyền truy cập phải ghi là **chưa xác minh**. [P1, P2]

## 5. Hành vi chi tiết của Credit Analyst theo từng giai đoạn

Mỗi giai đoạn ghi theo trật tự: **đầu vào → thao tác/xem xét → căn cứ của nhận định → kết quả → lỗi thường gặp/nhánh tiếp theo**. Các ví dụ về phương pháp phân tích là khung câu hỏi, không phải công thức phê duyệt cứng.

### S0 — RM tiền tiếp nhận (bối cảnh trước bàn giao)

- **Đầu vào:** nhu cầu vay, mô tả doanh nghiệp, sản phẩm, quy mô/kỳ hạn, nguồn trả nợ dự kiến, TSBĐ dự kiến; có thể xem KYC/hồ sơ khách hàng đã có. [B1–B3, Q1]
- **Việc làm:** phân biệt món vay, hạn mức, đầu tư dự án, theo ngành; xin bộ lõi và danh mục bổ sung phù hợp; đối thoại ban đầu về mục đích, vốn đối ứng, cơ sở hoạt động.
- **Kết quả:** tạo application trên LOS và lưu hồ sơ chính thức ở DMS/ECM theo quy trình hiện hữu; ghi nhận phần thiếu, lời giải thích và người chịu trách nhiệm thu thêm. Nếu không đáp ứng yêu cầu tối thiểu, RM giữ hồ sơ ở bước tiếp nhận, không trình analyst như một bộ đã sẵn sàng.
- **Vấn đề thường gặp:** chọn sai sản phẩm kéo theo sai checklist; doanh nghiệp gọi một khoản “vốn lưu động” nhưng chứng từ cho thấy chi đầu tư dài hạn; tài liệu cũ gửi lại cho hồ sơ mới.

### S1 — Analyst nhận case, kiểm kê hồ sơ và xác lập câu hỏi

- **File/hệ thống:** application LOS; danh sách file DMS; đề nghị vay, pháp lý, BCTC, phương án, chứng từ giao dịch, TSBĐ nếu có; hồ sơ lần trước và yêu cầu bổ sung của RM.
- **Việc làm:** kiểm đúng khách hàng, kỳ, phiên bản, chữ ký, loại hồ sơ, trang đọc được, quyền truy cập; lập `document_inventory` với mỗi file: loại, chủ thể, kỳ/as-of, ngày cấp, hiệu lực, nguồn, phiên bản, tình trạng đọc, liên kết application. Đánh dấu `MISSING`, `OUTDATED`, `WRONG_ENTITY`, `WRONG_PERIOD`, `DUPLICATE`, `UNREADABLE`, `PENDING_VALIDATION` theo vấn đề cụ thể.
- **Câu hỏi:** “Các chứng từ hiện có cho phép kiểm điều kiện chính nào? Còn thiếu gì để không đánh giá nhầm?” Đề nghị hoàn thiện chỉ những file gắn với câu hỏi đó; không đòi đồng loạt toàn bộ danh mục ở §3.
- **Kết quả:** một **intake note** và `gap_log`: tài liệu cần bổ sung, lý do cần, người cung cấp, mức ảnh hưởng, ngày hẹn. Case có thể tiếp tục các nhánh độc lập dù vài tài liệu còn thiếu; thiếu khoản cốt lõi phải ghi chưa thể kết luận.
- **Vấn đề:** BCTC hợp nhất và riêng lẻ để chung; thuyết minh thiếu; file scan không đọc được; hợp đồng thuộc pháp nhân liên quan thay vì bên vay; ngày CIC và ngày BCTC khác nhau.

### S2 — Xác minh pháp nhân, thẩm quyền ký và điều kiện hoạt động

- **File/hệ thống:** L01–L04, A01, A02; registry, KYC/AML theo quyền; Legal/Compliance nếu vướng.
- **Việc làm:** nối tên/MST từ application ↔ ĐKKD ↔ BCTC ↔ CIC/core; kiểm thời điểm hiệu lực của lần thay đổi; đọc điều lệ, nghị quyết và ủy quyền đúng giao dịch; kiểm ngành/giấy phép có điều kiện và phạm vi hoạt động. Một người “đại diện pháp luật” và một người “được phép phê chuẩn/giao kết khoản vay này” là hai câu hỏi khác nhau.
- **Căn cứ kết luận:** bản giấy tờ đang hiệu lực + tra cứu được cấp quyền + nghị quyết/ủy quyền phù hợp hạn mức, tài sản, ngày ký; nếu mâu thuẫn, cần ý kiến Legal hoặc văn bản cập nhật.
- **Kết quả:** `legal_profile`, `signing_authority_assessment`, danh sách giấy tờ/giải thích phải bổ sung; nêu rõ “đã xác minh / cần xác minh / chưa đủ căn cứ”.
- **Vấn đề:** MST hoặc tên thay đổi, nghị quyết chỉ thông qua khoản 30 tỷ trong khi application đã nâng 50 tỷ; ủy quyền hết hạn; giấy phép ngành không bao phủ sản phẩm thực tế.

### S3 — Vẽ nhóm doanh nghiệp và kiểm tra bên liên quan

- **File/hệ thống:** L05, ĐKKD/registry, thuyết minh BCTC, annual report, nghị quyết chuyển nhượng/tăng vốn; LOS/core theo quyền. [P1, P3]
- **Việc làm:** lập bảng **pháp nhân → quan hệ → tỷ lệ/quyền kiểm soát → hiệu lực từ/đến → nguồn chứng minh**; tách mẹ/con, cùng kiểm soát, liên kết, và bên bảo lãnh. Soi sự kiện mua/bán cổ phần ở giữa hai kỳ. Không suy quan hệ từ trùng tên, chung địa chỉ hay chỉ từ một sơ đồ tự khai.
- **Căn cứ kết luận:** tài liệu định danh và quan hệ ở đúng ngày xét; nơi có một nguồn, đánh dấu chưa kiểm tra độc lập; xác định rõ phạm vi đã xem.
- **Kết quả:** `entity_map_at_T`, danh sách bên cần tra exposure, quan hệ chắc/chưa chắc, yêu cầu làm rõ mối quan hệ đang thay đổi.
- **Vấn đề:** công ty con bán trước ngày thẩm định nhưng vẫn trong annual report; hai pháp nhân gần trùng tên; thiếu chứng cứ quyền kiểm soát gián tiếp; không được coi tập thực thể hiện biết là *đầy đủ tuyệt đối* khi nguồn không cho phép.

### S4 — Đối chiếu lịch sử tín dụng và exposure

- **File/hệ thống:** CIC, core banking, LOS cũ, BCTC/thuyết minh khoản vay, bảng kê dư nợ/doanh nghiệp tự khai, hợp đồng tín dụng/bảo lãnh khi cần.
- **Việc làm:** đặt **as-of date**; lấy dư nợ, facility/room chưa sử dụng, bảo lãnh/cam kết theo đúng định nghĩa của nguồn; đối chiếu CIC bên ngoài ↔ core nội bộ ↔ BCTC tự báo cáo; kiểm số dư đầu/cuối kỳ, rút vốn sau ngày BCTC, tất toán, khoản chuyển nhóm, lịch sử quá hạn. Với từng pháp nhân ở S3, lặp đúng các phép kiểm có dữ liệu; khử trùng facility khi tổng hợp.
- **Căn cứ kết luận:** số tiền + đơn vị + loại exposure + chủ thể + nguồn + ngày hiệu lực + mã facility/chứng từ đối chiếu; trước khi so giới hạn phải có phạm vi exposure tương ứng và quy định có hiệu lực theo ngày. **Một khoản lệch chưa giải thích không tự động là gian lận.**
- **Kết quả:** `debt_reconciliation`, `related_group_exposure`, danh sách khoản `MATCHED / EXPLAINED / UNEXPLAINED / NOT_OBSERVABLE`, cảnh báo quá hạn và câu hỏi tiếp theo. Giữ từng trục nguồn nếu không cùng semantics.
- **Vấn đề:** CIC trễ ngày, loan và guarantee bị cộng hai lần, hạn mức ≠ dư nợ, BCTC hợp nhất cộng khoản nội bộ, nợ công ty con khác nghĩa vụ của công ty mẹ, một facility xuất hiện ở hai nơi.

### S5 — Hiểu hoạt động kinh doanh và kiểm tra thực tế

- **File/hệ thống:** B01/B02/B05, BCTC/thuyết minh, hợp đồng của khách hàng/nhà cung cấp lớn, dữ liệu ngành tin cậy, biên bản khảo sát/phỏng vấn.
- **Việc làm:** vẽ vòng **mua đầu vào → sản xuất/tồn kho → bán hàng → phải thu → tiền về**; nhận diện biên lợi nhuận, mùa vụ, tập trung đối tác, sự phụ thuộc giấy phép/năng lực thi công, đơn hàng chưa nghiệm thu, năng lực cơ sở vật chất. Câu khách hàng kể phải được đối chiếu chứng từ và dữ liệu hoạt động.
- **Căn cứ kết luận:** hợp đồng có hiệu lực/điều kiện thực hiện, tài liệu giao nhận, lịch sử bán hàng và thực địa; phân biệt **đơn hàng đã ký** với **doanh thu đã ghi nhận** và **tiền đã thu**.
- **Kết quả:** `business_model_note`, rủi ro tập trung/triển khai, chứng cứ củng cố hoặc bác bỏ giả định tăng trưởng trong kế hoạch.
- **Vấn đề:** hợp đồng khung không cam kết số lượng; doanh thu dựa bên liên quan; kho thực tế không tương thích sản lượng; khách hàng lớn trả chậm hơn dự kiến.

### S6 — Tái lập và phân tích tài chính

- **File/hệ thống:** F01–F04, B02, BCTC kỳ trước, thuyết minh/ý kiến kiểm toán, dữ liệu giao dịch được phép.
- **Việc làm:** xác định đúng năm, kỳ, hợp nhất/riêng lẻ, đơn vị tiền và hồi tố; so các kỳ về doanh thu, biên lợi nhuận, đòn bẩy, thanh khoản, tồn kho, phải thu/phải trả, CFO và biến động nợ. Đi từ số tổng tới thuyết minh/sổ chi tiết; tính chỉ tiêu bằng công thức đã khai báo với đầu vào cụ thể; kiểm bằng thuế/giao dịch/hợp đồng nơi thích hợp.
- **Căn cứ kết luận:** bảng số từ đúng trang/dòng + cách tính + phạm vi so sánh; chênh lệch giữa BCTC, thuế, sao kê cần tìm nguyên nhân (kỳ ghi nhận, VAT, không qua ngân hàng, giao dịch nội bộ, thu hộ...), không mặc định một nguồn luôn “sai”. Ngưỡng đánh giá theo policy hoặc thông lệ ghi nhãn, không do model tự đặt.
- **Kết quả:** `financial_analysis` có bảng kỳ so sánh, điều chỉnh/normalization nếu có, rủi ro/chưa giải thích, tác động tới dự báo trả nợ.
- **Vấn đề:** doanh thu tăng nhưng CFO giảm, phải thu/tồn kho tăng nhanh, nợ ngoại bảng/bảo lãnh bị bỏ sót, số liệu thuộc hai phạm vi hợp nhất khác nhau, OCR nhầm dấu âm hoặc đơn vị nghìn/triệu.

### S7 — Kiểm mục đích vay, nhu cầu vốn và phương án

- **File/hệ thống:** A01, B02–B05, nghị quyết vay, kết quả S5/S6, thông tin giải ngân dự kiến, quy định về mục đích được/không được tài trợ tại ngày thẩm định.
- **Việc làm:** tách ba câu hỏi: **(1) Mục đích hợp lệ? (2) Giao dịch/nhu cầu có thực và quy mô hợp lý? (3) Có khả năng triển khai?** Với vốn lưu động: nối nhu cầu mua hàng ↔ tồn kho ↔ phải thu ↔ phải trả ↔ vốn tự có ↔ hạn mức hiện hữu; với dự án: nối tổng mức ↔ chứng từ đầu tư ↔ tiến độ ↔ vốn chủ sở hữu ↔ doanh thu dự kiến. So số xin vay, số chứng từ, vốn đối ứng và nghĩa vụ đã tài trợ trước đó.
- **Căn cứ kết luận:** văn bản có hiệu lực áp vào *đúng loại mục đích* + chứng từ giao dịch/phương án + tính toán tái lập được. Một hợp đồng lớn không đủ chứng minh cần vay bằng toàn bộ giá trị hợp đồng.
- **Kết quả:** `purpose_and_need_assessment`: mục đích, mức nhu cầu ước tính và phần không chứng minh được; đề xuất giữ/giảm/cơ cấu lại yêu cầu, hoặc dừng chờ chứng cứ.
- **Vấn đề:** hóa đơn đã thanh toán; giao dịch với bên liên quan không độc lập; lấy doanh thu dự kiến làm nhu cầu vốn; chứng từ dự án chưa được phê duyệt; một chi phí bị đề nghị tài trợ trùng.

### S8 — Kiểm nguồn trả nợ và kịch bản bất lợi

- **File/hệ thống:** B03, kết quả S4–S7, hợp đồng đầu ra, lịch thu tiền, lịch trả gốc/lãi hiện hữu, phương án giải ngân và lịch trả khoản mới.
- **Việc làm:** xây lịch **tiền vào thực tế/giả định → chi vận hành → thuế/đầu tư → nghĩa vụ nợ cũ → nghĩa vụ nợ mới** theo kỳ phù hợp; so chu kỳ thu tiền với kỳ hạn; kiểm thời điểm nhận tiền, không chỉ lợi nhuận trên giấy. Thử biến động có ý nghĩa của doanh thu, biên lợi nhuận, thu hồi công nợ, chi phí lãi vay/tiến độ dự án.
- **Căn cứ kết luận:** dữ liệu lịch sử và hợp đồng hỗ trợ giả định; phương pháp và kịch bản ghi rõ. TSBĐ/bảo lãnh là phương án giảm tổn thất/nguồn phụ theo cấu trúc tín dụng, không thay cho việc phân tích nguồn trả nợ chính.
- **Kết quả:** `repayment_assessment` nêu nguồn chính, thời điểm, vùng thiếu hụt, độ nhạy, nghĩa vụ dự kiến và phần phụ thuộc giả định chưa kiểm chứng.
- **Vấn đề:** có lãi nhưng thiếu tiền; kỳ hạn khoản vay ngắn hơn vòng chuyển đổi tiền; hợp đồng đầu ra chưa có cam kết thanh toán; khoản vay cũ đáo hạn cùng tháng khoản mới.

### S9 — Tài sản bảo đảm và điều kiện pháp lý liên quan

- **File/hệ thống:** C01–C02, hồ sơ bên bảo đảm, đăng ký quyền/biện pháp bảo đảm được tra theo quyền, biên bản hiện trạng, chứng thư định giá, ý kiến Legal/Valuation.
- **Việc làm:** xác định chủ sở hữu/người có quyền bảo đảm, tài sản mô tả đúng, tranh chấp/ràng buộc, các khoản đã được bảo đảm, khả năng đăng ký, kết quả định giá và thời hạn hiệu lực; phân biệt giá khách hàng, giá thẩm định, giá trị được ngân hàng chấp nhận; kiểm điều kiện phải xong **trước** giải ngân.
- **Căn cứ kết luận:** ý kiến/báo cáo chuyên trách và policy TSBĐ theo thời điểm; analyst ghi nhận, chất vấn chênh lệch, không tự thay chức năng định giá/pháp chế.
- **Kết quả:** `collateral_summary` gồm tài sản, người sở hữu, giá trị được chấp nhận nếu đã có, dư địa bảo đảm, điều kiện còn phải hoàn thiện.
- **Vấn đề:** tài sản bên thứ ba thiếu quyền ký, đã thế chấp, định giá hết hạn, hồ sơ đất và hiện trạng khác nhau, tài sản chuyên dùng thanh khoản yếu.

### S10 — Xếp hạng, giới hạn, tuân thủ và quyết định *kiến nghị*

- **File/hệ thống:** kết quả S2–S9, CIC/core/LOS, KYC/AML, rating/policy, giới hạn cấp tín dụng được xác nhận, quy định pháp luật có hiệu lực và ngoại lệ nếu áp dụng.
- **Việc làm:** tổng hợp rủi ro trên cùng mốc thời gian; xác nhận dữ liệu đầu vào của rating, giới hạn một khách hàng/nhóm liên quan, khẩu vị ngành, concentration, điều kiện khoản vay, vấn đề AML. Đưa điểm phản biện đến nhóm có thẩm quyền; cân nhắc cấu trúc giảm hạn mức, điều chỉnh kỳ hạn, điều kiện giải ngân, kiểm soát dòng tiền, covenant.
- **Căn cứ kết luận:** nguồn/phiên bản policy được phép xem + quy định hiện hành + dữ kiện case và các ngoại lệ có hồ sơ phê duyệt. **Thiếu policy nội bộ thì nêu “chưa đánh giá được theo policy X”**, không bịa cutoff. Cảnh báo CIC hoặc rủi ro tài chính không tự tạo quyết định từ chối máy móc; cần xem quy định áp dụng và thẩm quyền xử lý.
- **Kết quả:** `risk_issue_register`: từng rủi ro, evidence, độ chắc chắn, tác động, biện pháp giảm thiểu, chủ sở hữu hành động, thời hạn; `analyst_recommendation` có điều kiện, chưa phải quyết định phê duyệt.
- **Vấn đề:** lấy limit của cá nhân cho nhóm, bỏ bảo lãnh, double count exposure, dùng policy hết hiệu lực, kỳ vọng TSBĐ “chữa” mọi vấn đề về khả năng trả nợ.

### S11 — Viết tờ trình tín dụng và đóng gói chứng cứ

- **File/hệ thống:** các output S1–S10, hồ sơ gốc DMS, LOS application, rating, ý kiến các bộ phận, `gap_log` và `risk_issue_register`.
- **Việc làm:** viết Credit Proposal theo §6; mọi con số có kỳ/đơn vị/nguồn, mọi nhận định quan trọng có logic so sánh, mọi ngoại lệ có ai xử lý và khi nào; phân biệt **dữ kiện**, **giả định**, **đánh giá**, **kiến nghị**. Với chứng cứ chưa đủ, nêu rõ điều kiện hoàn thiện hoặc giới hạn của kiến nghị.
- **Kết quả:** `proposal_v1` và phụ lục: inventory, bảng tính, đối chiếu CIC/core/BCTC, sơ đồ nhóm, nguồn trả nợ, ý kiến Legal/Valuation, bảng điều kiện trước giải ngân và theo dõi sau giải ngân. Đính ID/locator để reviewer mở lại file gốc.
- **Vấn đề:** kết luận trong phần tóm tắt không khớp số ở phụ lục; dùng số BCTC kỳ cũ; trình “đề xuất duyệt” trong khi vấn đề pháp lý trọng yếu chưa có đường xử lý; viết điều kiện quá mơ hồ để hậu kiểm.

### S12 — Independent review, phản hồi và trình cấp có thẩm quyền

- **File/hệ thống:** proposal, hồ sơ gốc, policy/ủy quyền phê duyệt, ý kiến reviewer, phiên bản chỉnh sửa.
- **Việc làm của analyst:** trả lời challenge bằng nguồn cụ thể; nếu reviewer yêu cầu tài liệu mới, quay về bước liên quan (S2–S10), cập nhật phép tính và kết luận chịu ảnh hưởng; quản lý `proposal_v2` và log vì sao sửa. Reviewer/risk/approver làm phần việc thuộc thẩm quyền của họ.
- **Kết quả có thể xảy ra:** yêu cầu bổ sung; kiến nghị giữ/giảm/cấu trúc lại; cấp phê duyệt **chấp thuận, chấp thuận có điều kiện, giảm mức cấp hoặc từ chối** theo chính sách từng ngân hàng. Proposal là **đề xuất có căn cứ**, không phải quyết định tín dụng.
- **Vấn đề:** reviewer thay đổi hạn mức nhưng lịch dòng tiền và điều kiện không cập nhật; điều kiện sau phê duyệt bị hiểu sai là điều kiện đã hoàn tất; không lưu dấu phiên bản bị thay thế.

**Sau S12 — bối cảnh để proposal đủ dùng:** Credit Admin/Legal hoàn thiện hợp đồng và TSBĐ, Operations kiểm các điều kiện giải ngân, sau đó giám sát sử dụng vốn, thu nợ và covenant. Những bước này giúp analyst viết điều kiện kiểm được, nhưng **nằm ngoài endpoint “bản proposal cuối cùng” của file và ngoài phạm vi agent tự quyết định**. [Q1, P2]

## 6. Credit Proposal cuối cùng: 17 mục và đường đi từ chứng cứ tới kết luận

Đây là **bố cục tham chiếu** từ file quy trình `gpt_quytrinh(1).md`, không phải mẫu biểu bắt buộc của bất kỳ ngân hàng nào. Một ngân hàng có thể gộp/đổi tên mục; nội dung cần trả lời vẫn tương ứng. [Q2]

| # | Mục tờ trình | Đầu vào/bước tạo | Điều analyst phải viết ra hoặc kết luận có điều kiện |
|---:|---|---|---|
| 1 | **Customer** | A01–A02, L01–L04; S1–S2 | Đúng pháp nhân, MST, hoạt động, đại diện, thẩm quyền, các điểm pháp lý chưa xong. |
| 2 | **Ownership / Related parties** | L05, F01, registry; S3 | Cấu trúc nhóm tại ngày xét, quan hệ có căn cứ, phần chưa xác minh. |
| 3 | **Business overview** | B01–B02, khảo sát; S5 | Cách tạo tiền, chu kỳ kinh doanh, năng lực triển khai. |
| 4 | **Industry** | B05, dữ liệu ngành, giấy phép; S2/S5 | Điều kiện ngành, cơ hội và rủi ro có liên hệ trực tiếp tới khách hàng. |
| 5 | **Historical financials** | F01–F03; S6 | Bảng dữ liệu các kỳ đã chuẩn hóa scope, kỳ, đơn vị, hồi tố/ý kiến kiểm toán. |
| 6 | **Financial analysis** | F01–F04; S6 | Giải thích các biến động, chất lượng lợi nhuận/dòng tiền, điểm chưa khớp. |
| 7 | **Existing banking relationships** | X01–X03; S4 | Dư nợ, lịch sử, giao dịch, nghĩa vụ ở các nơi trong phạm vi quan sát. |
| 8 | **Requested facility** | A01–A02; S0/S1/S7 | Số đề nghị, loại facility, thời hạn, lịch sử thay đổi, cấu trúc đề xuất. |
| 9 | **Purpose of borrowing** | B02–B04, quy định áp dụng; S7 | Mục đích, nhu cầu được chứng minh, khoản chưa chứng minh/không phù hợp. |
| 10 | **Repayment source** | B03, F01–F04, lịch nợ; S8 | Nguồn tiền chính/phụ, lịch và kịch bản bất lợi, phần phụ thuộc giả định. |
| 11 | **Collateral** | C01–C02; S9 | Tài sản, chủ sở hữu, giá trị được chấp nhận, điều kiện và hạn chế. |
| 12 | **Credit exposure** | L05, X01–X03; S3–S4/S10 | Exposure khách hàng/nhóm theo phạm vi, as-of, dedup, loại nghĩa vụ; so giới hạn nếu đủ căn cứ. |
| 13 | **Risk rating** | Rating/KYC/policy; S10 | Điểm/hạng, dữ liệu đầu vào, hiệu lực, diễn giải theo policy; không tự tính giả khi thiếu mô hình. |
| 14 | **Key risks** | `risk_issue_register`; S2–S10 | Rủi ro xếp theo ảnh hưởng, chứng cứ và độ chắc chắn; tách chưa biết với đã phát hiện vi phạm. |
| 15 | **Mitigants** | S7–S10, ý kiến chuyên trách | Biện pháp nào xử lý rủi ro nào, ai thực hiện, bằng chứng kiểm hoàn thành. |
| 16 | **Covenants / conditions** | S8–S10 | Điều kiện trước giải ngân và nghĩa vụ sau vay: chỉ tiêu, ngày đo, nguồn dữ liệu, ngưỡng **theo phê duyệt/policy cụ thể**. |
| 17 | **Recommendation** | Tổng hợp 1–16; S11 | Kiến nghị số tiền/loại/kỳ hạn/bảo đảm/điều kiện; nêu lý do, ngoại lệ và lựa chọn nếu không chấp thuận nguyên đề nghị. |

### 6.1. Chuẩn tối thiểu cho một đoạn nhận định trong proposal

> **Câu hỏi:** Khoản vay hiện tại có khớp với báo cáo doanh nghiệp không?  
> **Dữ kiện:** BCTC riêng lẻ ngày T1 ghi X; CIC ngày T2 ghi Y; core ngày T3 ghi Z; mỗi con số kèm loại dư nợ/phạm vi.  
> **Đối chiếu:** T1 ≠ T2 ≠ T3; kiểm hợp đồng, lịch giải ngân/tất toán và pháp nhân liên quan.  
> **Đánh giá:** N tỷ chênh có/không có giải thích bằng chứng; phần M tỷ chưa thể quy về giao dịch nào.  
> **Hành động:** yêu cầu chứng từ, điều chỉnh nhận định exposure hoặc đưa thành điều kiện/điểm chờ review.  
> **Locator:** ID file, trang/ô bảng hoặc mã record, thời điểm tra và phiên bản quy định sử dụng.

Một chỉ số và một lời giải thích đều cần đường truy ngược. **Nguồn case chứng minh sự kiện; nguồn luật/policy là căn cứ áp dụng; phép tính là biến đổi có thể làm lại; suy luận của analyst là nhận định**, không được tráo vị trí bốn thứ này. [P3]

## 7. Khi gặp thiếu và mâu thuẫn: hành động thay vì nhảy đến nhãn PASS/FAIL

| Tình huống | Analyst làm tiếp | Đầu ra có thể ghi |
|---|---|---|
| Thiếu file cốt lõi khiến không thể xác minh pháp nhân/khoản vay | Gửi yêu cầu bổ sung cụ thể qua RM; ngừng kết luận nhánh chịu ảnh hưởng. | `PENDING_DOCUMENT` + ai cung cấp, vì sao cần. |
| Có file nhưng sai kỳ/sai pháp nhân/không đọc được | Xác minh metadata; lấy đúng file/bản gốc; không trích từ file sai. | `SOURCE_UNFIT` và locator cần thay thế. |
| Hai nguồn khác số vì khác thời điểm hoặc scope | Quy về as-of/pháp nhân/loại exposure; tìm event giải ngân/tất toán/hợp nhất. | `EXPLAINED_DIFFERENCE` nếu có chứng cứ; nếu chưa có thì `UNEXPLAINED_DIFFERENCE`. |
| Nguồn pháp lý/policy không rõ phiên bản hoặc không có quyền tra | Hỏi Legal/Risk hoặc dùng kho văn bản được cấp phép; hoãn kết luận về điều kiện/ngưỡng. | `RULE_UNVERIFIED` và câu hỏi chờ xác nhận. |
| Mục đích/khả năng trả nợ đáng nghi nhưng chưa đủ tài liệu | Xin hợp đồng, tiến độ, sổ chi tiết, sao kê, kiểm tra thực địa phù hợp; thử kịch bản. | Nhận định có điều kiện, không tự gán “fraud”. |
| Chứng cứ xác nhận trở ngại pháp lý/chính sách trọng yếu | Chuyển đúng chức năng/phê duyệt; ghi quy định, sự kiện, tác động và phương án xử lý có thể có. | Kiến nghị dừng/điều chỉnh/từ chối **theo thẩm quyền**, lưu căn cứ. |
| Reviewer đưa thêm câu hỏi | Quay về giai đoạn liên quan, bổ sung chứng cứ, cập nhật mọi mục phụ thuộc. | Proposal mới với change log và vấn đề đã/đang mở. |

## 8. Một lần xử lý giả định để hình dung quy mô công việc

**Tình huống minh họa, số liệu hoàn toàn giả định:** Công ty A đề nghị hạn mức vốn lưu động 50 tỷ. RM giao application kèm ĐKKD, điều lệ, nghị quyết, BCTC hai năm và quý gần nhất, phương án mua nguyên liệu, hợp đồng với khách hàng/nhà cung cấp, danh mục TSBĐ. Đây **chưa phải** kết luận rằng hồ sơ đã đủ.

1. Analyst ở **S1–S2** phát hiện nghị quyết chỉ phê chuẩn hạn mức 30 tỷ → yêu cầu nghị quyết bổ sung; đồng thời đối chiếu đại diện trên ĐKKD và người ký.
2. Ở **S3–S4**, thuyết minh BCTC cho thấy công ty con B và CIC có khoản vay mà bảng tự khai không nêu; tra quan hệ tại ngày xét và kiểm khoản đó là của A hay B, có phải nghĩa vụ/nhóm liên quan cần tính theo định nghĩa đang áp dụng hay không.
3. Ở **S5–S6**, doanh thu tăng nhưng phải thu tăng nhanh và CFO âm; analyst lấy sổ tuổi nợ và hợp đồng đầu ra, tránh kết luận từ một tỷ lệ riêng lẻ.
4. Ở **S7–S8**, đơn mua nguyên liệu và dự báo tiền về chỉ chứng minh được một phần nhu cầu 50 tỷ; analyst lập lịch mua, tồn kho, phải thu, vốn đối ứng, nợ đến hạn và đề xuất mức/điều kiện phù hợp với phần có chứng cứ.
5. Ở **S9–S10**, ý kiến định giá và Legal xác nhận TSBĐ còn điều kiện đăng ký; analyst đặt điều kiện giải ngân kiểm được, nhưng vẫn giữ phân tích nguồn trả nợ chính.
6. Ở **S11–S12**, proposal ghi rõ: số đề nghị ban đầu, số kiến nghị, ba điểm chưa giải thích, tài liệu chờ bổ sung, điều kiện trước giải ngân và căn cứ trong phụ lục. Reviewer có thể hỏi lại S4 hoặc S8; proposal được cập nhật rồi mới trình duyệt.

## 9. File này dùng thế nào cho Banking Agent

| Nhu cầu thiết kế | Lấy từ khung này | Giới hạn hiện tại |
|---|---|---|
| **Case data/onboarding** | Inventory §3; ID mapping §4; các nguồn theo application; trạng thái thiếu/trùng/sai kỳ. | Hồ sơ RM → LOS/DMS đã có sẵn; agent không tự tạo credit application. |
| **Hành vi người dùng/UI** | S1–S12: analyst mở case, tra chứng cứ, hỏi, ghi khoảng trống, xem investigation, tổng hợp. | Tờ trình 17 phần là đích nghiệp vụ; không đồng nghĩa hệ thống hiện đã sinh hoàn chỉnh tờ trình. |
| **Tool/evidence** | Mỗi câu hỏi ở §5 dẫn đến nguồn phù hợp; phân biệt Case Evidence và Domain Knowledge, lưu source locator/as-of. | Adapter chỉ có quyền đọc; thiếu hệ thống thật ở prototype thì mô phỏng phải ghi nguồn synthetic. |
| **Evaluation** | Dùng các lỗi/nhánh §7 tạo tình huống thật: thiếu file, sai entity, sai kỳ, trùng facility, mâu thuẫn được/không được giải thích. | Không biến mọi mục proposal thành claim cố định hay workflow cứng; Release 11 dùng investigation loop chung. |
| **MVP hiện hành theo các file đã cung cấp** | Tập trung S3–S4 (bên liên quan, dư nợ, exposure) và các câu hỏi khác theo năng lực/gate. | Analyst vẫn chịu trách nhiệm nhận định toàn hồ sơ và proposal; không ghi rằng agent phê duyệt hoặc đã xử lý hết S0–S12. [P2, P3] |

## 10. Nguồn, phạm vi sử dụng và chỗ cần xác nhận tại ngân hàng mục tiêu

- **[B1] BIDV:** [Hồ sơ vay vốn của doanh nghiệp gồm những gì](https://bidv.com.vn/bidv/bidv-blog/tin-dung/ho-so-vay-von-cua-doanh-nghiep-gom-nhung-gi); bản người dùng gửi: `bidv_hoso.txt`. Căn cứ công khai cho phân nhánh ngắn hạn, dự án/TSCĐ và hồ sơ theo ngành; **không phải SOP thẩm định**.
- **[B2] VPBank:** [Hồ sơ vay vốn doanh nghiệp bao gồm những gì](https://www.vpbank.com.vn/bi-kip-va-chia-se/sme-story-and-tips/sme-sat-category/ho-so-vay-von-doanh-nghiep); bản người dùng gửi: `vpbank_hoso.txt`. Căn cứ công khai cho bốn nhóm hồ sơ và quy trình tổng quan phía khách hàng.
- **[B3] Techcombank:** [Hồ sơ vay vốn của doanh nghiệp](https://techcombank.com/thong-tin/blog/ho-so-vay-von-cua-doanh-nghiep-gom-nhung-gi); bản người dùng gửi: `tech_hoso.txt`. Bài viết **tự ghi là tổng hợp thị trường, không đại diện duy nhất cho sản phẩm Techcombank**.
- **[Q1]** `tong_hop_quy_trinh_tham_dinh_tin_dung(1).md`: bản tổng hợp G0–G6, người tham gia, điểm xung đột và lưu ý không lấy tỷ số tham chiếu làm quy định. Là tài liệu nghiên cứu nội bộ của dự án, không xác nhận SOP riêng của ngân hàng.
- **[Q2]** `gpt_quytrinh(1).md`: bản quy trình chi tiết các chặng và danh sách **17 mục Credit Proposal**. Danh sách 17 mục là *khung minh họa được đề xuất trong file nghiên cứu*, không phải mẫu biểu được ba ngân hàng công bố.
- **[P1]** `RELEASE_05_Product_Flow_and_Case_Onboarding.md`: RM tạo application, qua intake gate, được assign cho analyst; case identity mapping.
- **[P2]** `RELEASE_10_End_to_End_Flow_Narrative.md`: workspace, DMS/CIC/core/LOS, giới hạn quyền của agent, human decision; phần kiến trúc ở file này phải được đọc cùng quyết định mới hơn của Release 11.
- **[P3]** `RELEASE_11_General_Knowledge_Grounded_Investigation_Architecture.md` + `RELEASE_07.1_Knowledge_Grounded_General_Investigation_Architecture(3).md`: phân biệt Domain Knowledge và Case Evidence; document discovery/extraction; vòng điều tra tổng quát và provenance.
- **[L1]** [Thông tư 39/2016/TT-NHNN trên CSDL VBPL](https://vbpl.vn/bongoaigiao/Pages/vbpq-toanvan.aspx?ItemID=118230) (đọc cùng văn bản sửa đổi và phiên bản có hiệu lực tại thời điểm xử lý). File này không đóng băng điều khoản hoặc một bộ ngưỡng theo một ngày bất biến.

**Chưa thể xác nhận từ nguồn công khai:** checklist hồ sơ bắt buộc của *một sản phẩm cụ thể* tại một chi nhánh/ngân hàng; tên thật, quyền và độ trễ của từng hệ thống nội bộ; công thức xếp hạng; ngưỡng policy; ma trận phân quyền phê duyệt; biểu mẫu tờ trình chính thức; ngân hàng nào yêu cầu bao nhiêu kỳ BCTC/sao kê. Khi có ngân hàng triển khai thực, cần lấy tài liệu được cấp quyền của ngân hàng để thay các phần [Q]/[T] và ghi phiên bản hiệu lực.
