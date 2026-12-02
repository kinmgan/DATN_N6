---
doc_id: P01_DemoBank_Credit_Policy
title: "DemoBank — Chính sách cấp tín dụng khách hàng doanh nghiệp (Synthetic Credit Policy)"
authority_level: SYNTHETIC_POLICY
is_synthetic: true
issuer: "DemoBank (ngân hàng giả lập phục vụ đồ án)"
version: "1.0"
pillar:
  - LEGAL
  - FINANCIAL
  - EXPOSURE
  - BUSINESS_PLAN
stages:
  - S1
  - S2
  - S3
  - S4
  - S5
  - S6
  - S7
  - S8
  - S10
effective_date: "2026-01-01"
status: EFFECTIVE
related_docs:
  - L01_TT39_cho_vay
  - L02_Luat_TCTD_2024_extract
  - L03_Luat_DN_2020_extract
  - L04_TT31_phan_loai_no
  - L05_TT15_CIC
  - P02_DemoBank_Collateral_Policy
---

# DemoBank — Chính sách cấp tín dụng khách hàng doanh nghiệp v1.0

> [!IMPORTANT]
> **ĐÂY LÀ CHÍNH SÁCH GIẢ LẬP (SYNTHETIC).** Mọi ngưỡng, tỷ lệ, cấp thẩm quyền trong file này do dự án tự thiết kế để demo, tham khảo thông lệ thị trường, **không phải** chính sách của BIDV, VPBank, Techcombank hay bất kỳ ngân hàng nào.
> Khi trích dẫn, Agent **bắt buộc** ghi: *"Theo chính sách nội bộ giả lập DemoBank (P01, mục …)"* và **không được** trình bày ngưỡng ở đây như quy định pháp luật.

## §0. Nguyên tắc áp dụng

### §0.1. Thứ bậc căn cứ
1. **Pháp luật** (`STATUTORY_LAW`, thư mục `01_statutory_law`) luôn ưu tiên cao nhất. Nếu P01 mâu thuẫn với pháp luật → áp dụng pháp luật và ghi nhận `POLICY_CONFLICT`.
2. **Chính sách nội bộ** (P01, P02) quy định ngưỡng chặt hơn hoặc chi tiết hơn pháp luật.
3. **Phương pháp luận** (`METHODOLOGY`) chỉ hướng dẫn cách tính/cách soi, không tạo ngưỡng.

### §0.2. Phân loại tiêu chí
Mỗi quy tắc có mã `POL-xxx-nnn` và một trong ba loại:

| Loại | Ý nghĩa | Khi vi phạm |
|---|---|---|
| **KNOCKOUT (KO)** | Tiêu chí loại trừ. | Không đề xuất cấp tín dụng. Chỉ trình ngoại lệ nếu quy tắc cho phép rõ. |
| **HARD** | Tiêu chí bắt buộc nhưng được phép ngoại lệ. | Phải trình ngoại lệ lên cấp thẩm quyền tại §7, kèm biện pháp giảm thiểu. |
| **SOFT** | Ngưỡng cảnh báo. | Ghi vào `risk_issue_register`, giải thích nguyên nhân; không bắt buộc trình ngoại lệ. |

### §0.3. Mốc thời gian
Mọi đánh giá thực hiện **tại ngày thẩm định (as-of date)**. Số liệu tài chính dùng BCTC năm gần nhất đã kết thúc; nếu ngày thẩm định cách ngày kết thúc năm tài chính > 6 tháng thì bổ sung BCTC quý/bán niên gần nhất.

---

## §1. Phạm vi và đối tượng khách hàng

### §1.1. Đối tượng
- Doanh nghiệp được thành lập và hoạt động hợp pháp tại Việt Nam (công ty TNHH, công ty cổ phần, công ty hợp danh, doanh nghiệp tư nhân).
- Không áp dụng cho: tổ chức tín dụng, công ty chứng khoán, quỹ đầu tư, cá nhân/hộ kinh doanh.

### §1.2. Điều kiện tối thiểu về khách hàng
| Mã | Tiêu chí | Loại |
|---|---|---|
| POL-CUS-001 | Có năng lực pháp luật dân sự; đáp ứng điều kiện vay vốn theo Điều 7 TT 39 (xem `L01_TT39_cho_vay`). | KO |
| POL-CUS-002 | Thời gian hoạt động thực tế trong ngành ≥ **24 tháng** (tính từ ngày có doanh thu đầu tiên). Doanh nghiệp mới thành lập thuộc nhóm có công ty mẹ/cổ đông chính hoạt động cùng ngành ≥ 36 tháng được xem xét ngoại lệ. | HARD |
| POL-CUS-003 | Có BCTC tối thiểu **2 năm** gần nhất; BCTC năm gần nhất đã nộp cơ quan thuế. Khoản vay ≥ **50 tỷ đồng** yêu cầu BCTC năm gần nhất **đã kiểm toán**. | HARD |
| POL-CUS-004 | Vốn chủ sở hữu tại BCTC gần nhất **> 0**. | KO |
| POL-CUS-005 | Không lỗ **2 năm liên tiếp** gần nhất (lợi nhuận sau thuế). | HARD |
| POL-CUS-006 | Không thuộc danh sách cấm vận/AML, không đang bị khởi tố, không bị tạm ngừng kinh doanh hoặc đang làm thủ tục giải thể/phá sản. | KO |
| POL-CUS-007 | Không thuộc đối tượng không được cấp tín dụng theo Điều 134 Luật TCTD 2024 (xem `L02_Luat_TCTD_2024_extract`). | KO |
| POL-CUS-008 | Nếu thuộc đối tượng bị hạn chế cấp tín dụng theo Điều 135 Luật TCTD 2024 → phải qua thẩm quyền phê duyệt theo luật, không được cấp tín dụng không có bảo đảm. | HARD |

---

## §2. Danh mục hồ sơ tối thiểu theo loại cấp tín dụng (S1)

> Mã hồ sơ tham chiếu theo §3 file `docs/KHUNG_NGHIEP_VU_CREDIT_ANALYST_TU_ONBOARD_DEN_PROPOSAL.md`.
> Ký hiệu: ● = bắt buộc trước khi thẩm định · ◐ = bắt buộc trước khi trình phê duyệt (có thể bổ sung trong quá trình) · ○ = khi phát sinh điều kiện · — = không yêu cầu.

### §2.1. Bảng hồ sơ tối thiểu

| Mã | Hồ sơ | VLĐ theo món | HMTD VLĐ | Dự án / TSCĐ | Ngành đặc thù |
|---|---|:---:|:---:|:---:|:---:|
| A01 | Giấy đề nghị vay vốn / cấp hạn mức | ● | ● | ● | ● |
| L01 | Giấy chứng nhận đăng ký doanh nghiệp (bản hiện hành + các lần thay đổi) | ● | ● | ● | ● |
| L02 | Điều lệ hiện hành; quyết định bổ nhiệm người đại diện/Giám đốc/Kế toán trưởng; giấy tờ định danh người ký; văn bản ủy quyền (nếu có) | ● | ● | ● | ● |
| L03 | Nghị quyết/Quyết định của cấp có thẩm quyền về vay vốn và bảo đảm | ● | ● | ● | ● |
| L04 | Giấy phép/điều kiện kinh doanh ngành nghề có điều kiện | ○ | ○ | ○ | ● |
| L05 | Danh sách công ty mẹ/con/liên kết, cổ đông/thành viên góp vốn ≥ 5% | ◐ | ● | ● | ● |
| F01 | BCTC 2 năm gần nhất + kỳ gần nhất (kèm thuyết minh; báo cáo kiểm toán nếu thuộc POL-CUS-003) | ● | ● | ● | ● |
| F02 | Tờ khai thuế GTGT 12 tháng gần nhất; quyết toán thuế TNDN năm gần nhất | ◐ | ● | ◐ | ◐ |
| F03 | Chi tiết công nợ phải thu, phải trả, tồn kho, vay nợ tại ngày gần nhất | ◐ | ● | ◐ | ◐ |
| F04 | Sao kê tài khoản thanh toán tại các TCTD khác 6–12 tháng gần nhất | ◐ | ● | ○ | ◐ |
| B01 | Hồ sơ năng lực/giới thiệu doanh nghiệp | ◐ | ● | ● | ● |
| B02 | Hợp đồng/PO/hóa đơn đầu vào và hợp đồng đầu ra của **món vay cụ thể** | ● | ◐ (hợp đồng mẫu/khung với đối tác chính) | ○ | ● |
| B03 | Phương án sử dụng vốn và trả nợ | ● | ● (kế hoạch SXKD năm) | ● | ● |
| B04 | Hồ sơ dự án: chủ trương/quyết định đầu tư, giấy phép xây dựng, dự án khả thi/FS, tổng mức đầu tư, hợp đồng thi công/mua sắm | — | — | ● | ○ |
| B05 | Hồ sơ năng lực ngành: hợp đồng thi công + nghiệm thu; giấy phép dược; chứng chỉ năng lực... | — | — | ○ | ● |
| C01 | Hồ sơ pháp lý tài sản bảo đảm | ○ | ○ | ● (nếu có TSBĐ) | ○ |
| C02 | Chứng thư định giá, kết quả tra cứu đăng ký biện pháp bảo đảm | ○ | ○ | ◐ | ○ |
| X01 | Báo cáo CIC doanh nghiệp + người đại diện pháp luật + bên bảo lãnh/bên bảo đảm (do ngân hàng tra) | ● | ● | ● | ● |
| X02 | Thông tin dư nợ/hạn mức tại DemoBank (core banking) | ● | ● | ● | ● |
| X04 | Biên bản thẩm định thực tế/khảo sát cơ sở SXKD | ◐ | ● | ● | ● |

### §2.2. Quy tắc về hiệu lực hồ sơ

| Mã | Quy tắc | Loại |
|---|---|---|
| POL-DOC-001 | Báo cáo CIC có ngày tra cứu không quá **30 ngày** trước ngày trình phê duyệt. | HARD |
| POL-DOC-002 | ĐKKD phải là bản thay đổi **mới nhất**; tên, MST, người đại diện phải khớp với A01, BCTC, CIC. | KO nếu sai pháp nhân; HARD nếu chỉ lệch thông tin chưa cập nhật |
| POL-DOC-003 | Nghị quyết vay vốn phải bao phủ **số tiền, loại cấp tín dụng, thời hạn, TSBĐ** đang đề nghị. Số tiền đề nghị > số tiền được nghị quyết phê chuẩn → bổ sung nghị quyết trước khi trình. | HARD |
| POL-DOC-004 | Văn bản ủy quyền ký phải còn hiệu lực tại ngày ký hợp đồng và phạm vi ủy quyền bao gồm giao dịch vay/bảo đảm. | HARD |
| POL-DOC-005 | Hồ sơ scan không đọc được, sai kỳ, sai pháp nhân → đánh dấu `SOURCE_UNFIT`, không được dùng làm căn cứ nhận định. | HARD |
| POL-DOC-006 | Thiếu hồ sơ ● → không bắt đầu thẩm định nhánh liên quan (`PENDING_DOCUMENT`). Thiếu hồ sơ ◐ tại thời điểm trình → phải trình ngoại lệ hoặc đưa vào điều kiện trước giải ngân. | HARD |

---

## §3. Pháp lý và thẩm quyền (S2–S3)

| Mã | Quy tắc | Loại |
|---|---|---|
| POL-LEG-001 | Người ký hợp đồng tín dụng phải là người đại diện theo pháp luật trên ĐKKD hoặc người được ủy quyền hợp lệ (xem `L03_Luat_DN_2020_extract`, Điều 12–13). | KO |
| POL-LEG-002 | Hợp đồng vay/bảo đảm có giá trị thuộc thẩm quyền của HĐTV/HĐQT/ĐHĐCĐ theo Luật Doanh nghiệp hoặc Điều lệ → phải có nghị quyết của đúng cơ quan đó. Ngưỡng tham chiếu: **≥ 35% tổng tài sản** (CTCP) hoặc ≥ 50% (công ty TNHH 2TV, nếu Điều lệ không quy định khác) theo BCTC gần nhất. | HARD |
| POL-LEG-003 | Khi bên bảo đảm/bên bảo lãnh là **người có liên quan** của bên vay → kiểm tra thủ tục chấp thuận giao dịch với người có liên quan (Điều 67, 167 Luật DN). | HARD |
| POL-LEG-004 | Ngành nghề có điều kiện: giấy phép phải còn hiệu lực **≥ thời hạn khoản vay** hoặc có cam kết gia hạn; phạm vi giấy phép bao phủ hoạt động được tài trợ. | HARD |
| POL-LEG-005 | Thay đổi người đại diện pháp luật hoặc chủ sở hữu chi phối (≥ 51%) trong vòng **6 tháng** trước ngày đề nghị vay → cảnh báo, phải giải thích lý do và đánh giá ảnh hưởng. | SOFT |
| POL-LEG-006 | Tăng vốn điều lệ trong vòng 6 tháng trước ngày đề nghị vay mà chưa có chứng từ góp vốn (sao kê/biên bản góp vốn) → không ghi nhận phần vốn tăng khi tính vốn đối ứng. | HARD |
| POL-LEG-007 | Phải lập sơ đồ nhóm khách hàng liên quan (`entity_map_at_T`) theo định nghĩa *người có liên quan* tại Khoản 24 Điều 4 Luật TCTD 2024 cho mọi khoản cấp tín dụng ≥ **20 tỷ đồng**. | HARD |

---

## §4. Lịch sử tín dụng (CIC) và Exposure (S4)

### §4.1. Lịch sử nợ của khách hàng

> Nhóm nợ áp dụng theo `L04_TT31_phan_loai_no`. Phạm vi kiểm tra: bên vay, **người đại diện theo pháp luật**, **thành viên/cổ đông chi phối**, bên bảo lãnh, và các doanh nghiệp trong nhóm liên quan đã xác định ở POL-LEG-007.

| Mã | Tình trạng tại CIC / core banking | Xử lý | Loại |
|---|---|---|---|
| POL-CIC-001 | Bên vay **đang có** nợ nhóm 2 tại bất kỳ TCTD nào tại ngày tra cứu. | Không đề xuất cấp mới cho đến khi chuyển về nhóm 1, trừ khoản cấp tín dụng để cơ cấu/xử lý nợ được Khối QLRR chấp thuận. | HARD |
| POL-CIC-002 | Bên vay **đang có** nợ nhóm 3–5 (nợ xấu) tại bất kỳ TCTD nào. | Không cấp tín dụng. | KO |
| POL-CIC-003 | Có phát sinh nợ nhóm 2 trong vòng **12 tháng** gần nhất (đã trả hết/chuyển về nhóm 1). | Được xem xét; analyst phải nêu nguyên nhân, số ngày quá hạn, số lần. Nếu ≥ 2 lần hoặc quá hạn > 30 ngày → trình ngoại lệ. | SOFT / HARD |
| POL-CIC-004 | Có phát sinh nợ nhóm 3–5 trong vòng **36 tháng** gần nhất. | Không cấp tín dụng. | KO |
| POL-CIC-005 | Có phát sinh nợ nhóm 3–5 trong khoảng **từ trên 36 đến 60 tháng** gần nhất. | Chỉ xem xét nếu đã tất toán toàn bộ, có TSBĐ đáp ứng P02 và được cấp **Hội đồng tín dụng** phê duyệt. | HARD |
| POL-CIC-006 | Có nợ được cơ cấu lại thời hạn trả nợ trong vòng **24 tháng** gần nhất. | Cảnh báo; đánh giá lại khả năng trả nợ, không coi là nợ nhóm 1 "sạch". | SOFT |
| POL-CIC-007 | Người đại diện pháp luật/cổ đông chi phối/bên bảo lãnh **đang có** nợ nhóm 3–5. | Không cấp tín dụng nếu là cổ đông chi phối/bên bảo lãnh; trình ngoại lệ nếu chỉ là người đại diện không sở hữu vốn. | KO / HARD |
| POL-CIC-008 | Doanh nghiệp khác trong nhóm liên quan **đang có** nợ nhóm 3–5. | Đánh giá ảnh hưởng lây lan (dòng tiền chung, bảo lãnh chéo); trình ngoại lệ. | HARD |
| POL-CIC-009 | Quan hệ tín dụng tại > **5 TCTD** đồng thời. | Cảnh báo phân tán quan hệ; yêu cầu giải trình nhu cầu. | SOFT |

### §4.2. Đối chiếu dư nợ

| Mã | Quy tắc | Loại |
|---|---|---|
| POL-EXP-001 | Tổng dư nợ phải được đối chiếu tối thiểu 3 nguồn: **CIC ↔ core banking DemoBank ↔ thuyết minh BCTC/bảng kê dư nợ tự khai**, cùng as-of date hoặc có điều chỉnh theo giải ngân/tất toán giữa kỳ. | HARD |
| POL-EXP-002 | Chênh lệch dư nợ chưa giải thích (`UNEXPLAINED_DIFFERENCE`) > **5% tổng dư nợ** hoặc > **2 tỷ đồng** (lấy số nhỏ hơn) → yêu cầu khách hàng giải trình bằng chứng từ trước khi trình. | HARD |
| POL-EXP-003 | Khi tổng hợp exposure: **không cộng trùng** hạn mức và dư nợ của cùng facility; cam kết ngoại bảng (bảo lãnh, L/C) tính theo số dư đang phát hành. | HARD |
| POL-EXP-004 | Khoản vay không được khách hàng kê khai nhưng xuất hiện trên CIC → ghi nhận `UNDISCLOSED_DEBT`, coi là rủi ro trung thực thông tin. | HARD |

### §4.3. Giới hạn cấp tín dụng và tập trung

| Mã | Quy tắc | Loại |
|---|---|---|
| POL-LIM-001 | Tổng mức cấp tín dụng của DemoBank với **một khách hàng** và **một khách hàng + người có liên quan** không vượt giới hạn theo Điều 136 Luật TCTD 2024 tại ngày thẩm định (đối chiếu lộ trình trong `L02_Luat_TCTD_2024_extract`). Vốn tự có giả lập của DemoBank: **20.000 tỷ đồng**. | KO |
| POL-LIM-002 | **Giới hạn nội bộ** (chặt hơn luật): một khách hàng ≤ **8%** vốn tự có; một khách hàng + người có liên quan ≤ **12%** vốn tự có. Vượt giới hạn nội bộ nhưng trong giới hạn luật → trình **Hội đồng tín dụng**. | HARD |
| POL-LIM-003 | Tỷ trọng dư nợ của DemoBank trên tổng dư nợ của khách hàng tại các TCTD (theo CIC) > **70%** → cảnh báo tập trung rủi ro vào DemoBank. | SOFT |
| POL-LIM-004 | Tổng dư nợ toàn hệ thống TCTD của khách hàng (sau khoản vay mới) không vượt **3 lần vốn chủ sở hữu** (trừ ngành Xây lắp/Thương mại theo §5.2). | HARD |

---

## §5. Ngưỡng tài chính tham chiếu (S6)

### §5.1. Định nghĩa chỉ tiêu (công thức chuẩn của DemoBank)

| Chỉ tiêu | Công thức | Nguồn số liệu |
|---|---|---|
| **Current Ratio** (Hệ số thanh toán hiện hành) | Tài sản ngắn hạn ÷ Nợ ngắn hạn | Bảng cân đối kế toán |
| **Quick Ratio** (Hệ số thanh toán nhanh) | (Tài sản ngắn hạn − Hàng tồn kho) ÷ Nợ ngắn hạn | Bảng cân đối kế toán |
| **D/E** (Nợ phải trả/Vốn chủ sở hữu) | Tổng nợ phải trả ÷ Vốn chủ sở hữu | Bảng cân đối kế toán |
| **Debt/EBITDA** | Tổng nợ vay có chịu lãi (ngắn + dài hạn, gồm khoản vay mới đề xuất) ÷ EBITDA | BCĐKT + KQKD + thuyết minh khấu hao |
| **EBITDA** | Lợi nhuận trước thuế + Chi phí lãi vay + Khấu hao TSCĐ | KQKD + LCTT/thuyết minh |
| **ICR** (Khả năng thanh toán lãi vay) | EBIT ÷ Chi phí lãi vay | KQKD |
| **DSCR** (Khả năng trả nợ) | (Lợi nhuận sau thuế + Khấu hao + Chi phí lãi vay) ÷ (Nợ gốc dài hạn đến hạn trong kỳ + Chi phí lãi vay) | KQKD + lịch trả nợ; với dự án dùng dòng tiền dự phóng từng năm |
| **ROS** (Biên lợi nhuận ròng) | Lợi nhuận sau thuế ÷ Doanh thu thuần | KQKD |
| **CFO** | Lưu chuyển tiền thuần từ hoạt động kinh doanh | Báo cáo lưu chuyển tiền tệ |
| **Vòng quay VLĐ** | Doanh thu thuần ÷ Tài sản ngắn hạn bình quân | KQKD + BCĐKT |

> Số liệu dùng BCTC **riêng lẻ của bên vay**. Nếu bên vay là công ty mẹ có BCTC hợp nhất thì phân tích cả hai và ghi rõ đang dùng phạm vi nào.

### §5.2. Bảng ngưỡng theo nhóm ngành

| Chỉ tiêu | Thương mại / Phân phối | Sản xuất / Chế biến | Xây lắp / Thi công | Loại |
|---|:---:|:---:|:---:|---|
| Current Ratio | ≥ 1,10 | ≥ 1,00 | ≥ 1,05 | SOFT |
| Quick Ratio | ≥ 0,50 | ≥ 0,50 | ≥ 0,60 | SOFT |
| D/E | ≤ 3,5 | ≤ 2,5 | ≤ 4,0 | HARD |
| Debt/EBITDA | ≤ 4,0 | ≤ 4,5 | ≤ 4,0 | HARD |
| ICR | ≥ 2,0 | ≥ 2,0 | ≥ 1,8 | HARD |
| DSCR (khoản vay trung dài hạn) | ≥ 1,20 | ≥ 1,25 | ≥ 1,20 | HARD |
| ROS | > 0 | > 0 | > 0 | SOFT |
| CFO | Dương ít nhất 1 trong 2 năm gần nhất | Dương ít nhất 1 trong 2 năm gần nhất | Dương ít nhất 1 trong 2 năm gần nhất | SOFT |

> Với khoản cấp **dự án đầu tư**, DSCR bình quân suốt vòng đời dự án ≥ **1,30** và DSCR từng năm (sau ân hạn) ≥ **1,10** (HARD). Ngành không thuộc 3 nhóm trên → áp dụng cột **Sản xuất / Chế biến** và ghi chú `INDUSTRY_PROXY`.

### §5.3. Cảnh báo chất lượng tài chính (SOFT, bắt buộc giải thích)

| Mã | Dấu hiệu |
|---|---|
| POL-FIN-001 | Doanh thu tăng > 20% nhưng CFO âm hoặc giảm. |
| POL-FIN-002 | Kỳ thu tiền bình quân hoặc số ngày tồn kho tăng > **30 ngày** so với năm trước. |
| POL-FIN-003 | Phải thu từ bên liên quan > **20%** tổng phải thu, hoặc doanh thu từ bên liên quan > **30%** doanh thu. |
| POL-FIN-004 | Doanh thu trên BCTC chênh > **10%** so với doanh thu trên tờ khai thuế GTGT cùng kỳ (sau khi loại trừ khác biệt thời điểm ghi nhận). |
| POL-FIN-005 | Doanh số ghi có qua tài khoản các TCTD (đã loại giải ngân vay, chuyển nội bộ, góp vốn) < **50%** doanh thu BCTC. |
| POL-FIN-006 | BCTC kiểm toán có ý kiến **ngoại trừ**; ý kiến **trái ngược/từ chối** → chuyển thành HARD. |
| POL-FIN-007 | Dùng nợ ngắn hạn tài trợ tài sản dài hạn (vốn lưu động ròng âm). |

---

## §6. Phương án kinh doanh, nhu cầu vốn và nguồn trả nợ (S5, S7, S8)

### §6.1. Mục đích vay

| Mã | Quy tắc | Loại |
|---|---|---|
| POL-PUR-001 | Mục đích vay không thuộc các nhu cầu vốn không được cho vay theo Điều 8 TT 39 (`L01_TT39_cho_vay`). | KO |
| POL-PUR-002 | Không tài trợ: thanh toán chi phí đã phát sinh/hóa đơn đã thanh toán quá **6 tháng** (đối với VLĐ) trước ngày giải ngân; góp vốn/mua cổ phần; cho vay lại bên thứ ba. | KO |
| POL-PUR-003 | Giao dịch đầu vào/đầu ra với bên liên quan chiếm > **30%** giá trị phương án → phải chứng minh giá giao dịch theo thị trường và luồng hàng thực tế. | HARD |
| POL-PUR-004 | Vay "vốn lưu động" nhưng chứng từ cho thấy chi đầu tư TSCĐ/dự án → phân loại lại sản phẩm, áp dụng tiêu chí dự án. | HARD |

### §6.2. Nhu cầu vốn và vốn đối ứng

| Mã | Quy tắc | Loại |
|---|---|---|
| POL-NED-001 | **VLĐ theo món:** số tiền vay ≤ **80%** tổng chi phí của phương án (khách hàng tham gia vốn tự có ≥ 20%). | HARD |
| POL-NED-002 | **HMTD VLĐ:** hạn mức ≤ Nhu cầu VLĐ kế hoạch − Vốn chủ sở hữu tham gia VLĐ − Vốn vay TCTD khác dùng cho VLĐ. Trong đó Nhu cầu VLĐ = Tổng chi phí SXKD kế hoạch ÷ Vòng quay VLĐ kế hoạch. Vòng quay kế hoạch không được nhanh hơn thực tế năm gần nhất quá **20%** nếu không có căn cứ. | HARD |
| POL-NED-003 | Doanh thu kế hoạch tăng > **30%** so với thực hiện năm gần nhất → phải có hợp đồng đầu ra đã ký chứng minh tối thiểu **50%** phần tăng thêm. | HARD |
| POL-NED-004 | **Dự án/TSCĐ:** vốn tự có ≥ **30%** tổng mức đầu tư (≥ **20%** nếu là máy móc thiết bị phục vụ SXKD hiện hữu). Vốn tự có phải được giải ngân trước hoặc song song theo tỷ lệ. | HARD |
| POL-NED-005 | Chỉ tài trợ phần nhu cầu **có chứng từ** chứng minh; phần không chứng minh được phải loại khỏi số kiến nghị. | HARD |

### §6.3. Thời hạn và nguồn trả nợ

| Mã | Quy tắc | Loại |
|---|---|---|
| POL-REP-001 | Thời hạn mỗi khoản giải ngân VLĐ ≤ chu kỳ SXKD của phương án và tối đa **9 tháng** (12 tháng với nông nghiệp/xây lắp có hồ sơ chứng minh chu kỳ). | HARD |
| POL-REP-002 | Thời hạn HMTD tối đa **12 tháng**. | HARD |
| POL-REP-003 | Thời hạn vay dự án ≤ thời gian hoàn vốn của dự án + **1 năm**, tối đa **10 năm** (BĐS: 7 năm); ân hạn gốc ≤ thời gian xây dựng + 6 tháng. | HARD |
| POL-REP-004 | Nguồn trả nợ chính phải là **dòng tiền từ hoạt động SXKD/phương án**. TSBĐ chỉ là nguồn trả nợ thứ cấp, không được dùng để bù đắp phương án không khả thi. | KO |
| POL-REP-005 | **Stress test bắt buộc** cho khoản vay trung dài hạn và HMTD ≥ 20 tỷ: (a) doanh thu −15%; (b) kỳ thu tiền +30 ngày; (c) lãi suất +2%/năm. Sau stress, DSCR ≥ **1,00** (HARD); nếu < 1,00 phải có biện pháp giảm thiểu (bảo lãnh, cam kết hỗ trợ của công ty mẹ, quỹ dự phòng trả nợ). | HARD |
| POL-REP-006 | Lịch trả nợ khoản mới trùng thời điểm đáo hạn của khoản vay lớn khác (≥ 20% tổng dư nợ) trong cùng tháng → cảnh báo áp lực thanh khoản. | SOFT |

### §6.4. Cấp tín dụng không có tài sản bảo đảm

| Mã | Quy tắc | Loại |
|---|---|---|
| POL-UNS-001 | Chỉ xem xét cho khách hàng có xếp hạng nội bộ **AA trở lên**, quan hệ với DemoBank ≥ 24 tháng không phát sinh nợ quá hạn, đáp ứng toàn bộ ngưỡng HARD tại §5.2. | HARD |
| POL-UNS-002 | Dư nợ không có TSBĐ ≤ **30%** tổng dư nợ của khách hàng tại DemoBank và ≤ **20 tỷ đồng**. | HARD |
| POL-UNS-003 | Không cấp tín dụng không có bảo đảm cho đối tượng bị hạn chế theo Điều 135 Luật TCTD 2024. | KO |

---

## §7. Khẩu vị rủi ro, ngành hạn chế và cơ chế ngoại lệ (S10)

### §7.1. Phân loại ngành

| Phân loại | Ngành (ví dụ) | Chính sách |
|---|---|---|
| **Khuyến khích** | Sản xuất xuất khẩu, nông nghiệp công nghệ cao, công nghiệp hỗ trợ, năng lượng tái tạo đã vận hành thương mại, logistics, y tế | Áp dụng chính sách chuẩn. |
| **Thận trọng** | Bất động sản kinh doanh, xây lắp, thép, vật liệu xây dựng, vận tải biển, thủy sản, dệt may, khai khoáng | Tối đa **Debt/EBITDA thấp hơn 0,5** so với bảng §5.2; bắt buộc TSBĐ ≥ 100% dư nợ theo giá trị được chấp nhận tại P02; phê duyệt từ cấp **Khối QLRR**. |
| **Hạn chế** | Kinh doanh chứng khoán, vàng miếng, tiền ảo, kinh doanh casino/trò chơi có thưởng, dự án BĐS chưa đủ pháp lý, nhà máy nhiệt điện than mới | Không cấp tín dụng mới; chỉ duy trì/thu hồi khoản hiện hữu. |
| **Cấm** | Ngành nghề cấm đầu tư kinh doanh theo Luật Đầu tư; nhu cầu vốn cấm theo Điều 8 TT 39 | Không cấp tín dụng (KO). |

### §7.2. Rủi ro môi trường – xã hội
| Mã | Quy tắc | Loại |
|---|---|---|
| POL-ESG-001 | Dự án thuộc danh mục phải lập báo cáo đánh giá tác động môi trường (ĐTM) → phải có quyết định phê duyệt ĐTM/giấy phép môi trường trước giải ngân. | HARD |
| POL-ESG-002 | Doanh nghiệp bị xử phạt vi phạm môi trường/lao động nghiêm trọng trong 24 tháng gần nhất → trình ngoại lệ. | HARD |

### §7.3. Ma trận thẩm quyền phê duyệt (giả lập)

| Tổng mức cấp tín dụng của khách hàng + nhóm liên quan tại DemoBank | Cấp phê duyệt thông thường | Cấp phê duyệt ngoại lệ HARD |
|---|---|---|
| ≤ 20 tỷ đồng | Giám đốc chi nhánh | Trưởng phòng Thẩm định Hội sở |
| > 20 – 100 tỷ đồng | Trưởng phòng Thẩm định Hội sở | Giám đốc Khối Quản lý rủi ro |
| > 100 – 500 tỷ đồng | Giám đốc Khối Quản lý rủi ro | Hội đồng tín dụng |
| > 500 tỷ đồng hoặc vượt giới hạn nội bộ POL-LIM-002 | Hội đồng tín dụng | Hội đồng quản trị |
| Đối tượng bị hạn chế theo Điều 135 Luật TCTD 2024 | Theo thẩm quyền quy định tại luật | — |

### §7.4. Quy tắc trình ngoại lệ (Escalation)
1. **Khi nào phải escalate:**
   - Vi phạm bất kỳ tiêu chí **HARD** nào.
   - Từ **3 tiêu chí SOFT** trở lên bị vi phạm đồng thời trong cùng hồ sơ.
   - Có `UNEXPLAINED_DIFFERENCE` vượt ngưỡng POL-EXP-002 hoặc phát hiện `UNDISCLOSED_DEBT`.
   - Ngành thuộc nhóm **Thận trọng**.
2. **Nội dung tờ trình ngoại lệ bắt buộc có:** mã quy tắc bị vi phạm; giá trị thực tế vs ngưỡng; nguyên nhân có chứng cứ; biện pháp giảm thiểu cụ thể (TSBĐ bổ sung, bảo lãnh, covenant, giảm hạn mức, rút ngắn thời hạn, kiểm soát dòng tiền); người chịu trách nhiệm theo dõi.
3. **Không được trình ngoại lệ** đối với tiêu chí **KO**, trừ khi quy tắc nêu rõ cho phép.
4. Analyst **chỉ kiến nghị**; quyết định thuộc cấp thẩm quyền tại §7.3.

---

## §8. Điều kiện và cam kết (Covenants) mẫu

| Mã | Loại | Nội dung mẫu | Thời điểm kiểm tra |
|---|---|---|---|
| POL-COV-001 | Trước giải ngân | Hoàn tất ký kết, công chứng, đăng ký biện pháp bảo đảm theo P02 §4. | Trước lần giải ngân đầu tiên |
| POL-COV-002 | Trước giải ngân | Bổ sung nghị quyết/ủy quyền còn thiếu; nộp chứng từ góp vốn đối ứng. | Trước giải ngân |
| POL-COV-003 | Mỗi lần giải ngân | Chứng từ chứng minh mục đích sử dụng vốn (hợp đồng, hóa đơn, đề nghị thanh toán); giải ngân trực tiếp cho bên thụ hưởng tối thiểu **70%**. | Từng lần giải ngân |
| POL-COV-004 | Sau giải ngân | Doanh số luân chuyển qua tài khoản DemoBank ≥ tỷ lệ dư nợ DemoBank/tổng dư nợ toàn hệ thống. | Hàng quý |
| POL-COV-005 | Sau giải ngân | Duy trì D/E và DSCR theo ngưỡng §5.2. | Hàng năm theo BCTC |
| POL-COV-006 | Sau giải ngân | Không chia cổ tức bằng tiền vượt **50%** lợi nhuận sau thuế khi DSCR < 1,5; không vay thêm tại TCTD khác vượt 20% dư nợ hiện hữu khi chưa thông báo DemoBank. | Hàng năm / sự kiện |
| POL-COV-007 | Sau giải ngân | Nộp BCTC quý trong vòng 45 ngày, BCTC năm trong vòng 120 ngày kể từ kết thúc kỳ. | Định kỳ |
| POL-COV-008 | Sau giải ngân | Kiểm tra sử dụng vốn vay theo Điều 24 TT 39, tối đa **90 ngày** sau mỗi lần giải ngân. | Định kỳ |

---

## §9. Hướng dẫn Agent sử dụng file này

- Khi một ngưỡng được dùng làm căn cứ, trích theo dạng: `[P01 · POL-FIN-xxx · SYNTHETIC]`.
- Nếu câu hỏi cần ngưỡng **không có** trong P01/P02 → trả `RULE_UNVERIFIED`, **không tự đặt ngưỡng**.
- Nếu một tiêu chí cần số liệu chưa có trong hồ sơ → trả `PENDING_DOCUMENT` kèm mã hồ sơ ở §2.1.
- Vi phạm tiêu chí ≠ quyết định từ chối: Agent chỉ ghi nhận vi phạm, mức độ (KO/HARD/SOFT), và hướng xử lý theo §7.4.
