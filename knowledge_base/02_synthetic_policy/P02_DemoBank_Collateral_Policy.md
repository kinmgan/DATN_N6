---
doc_id: P02_DemoBank_Collateral_Policy
title: "DemoBank — Chính sách tài sản bảo đảm (Synthetic Collateral Policy)"
authority_level: SYNTHETIC_POLICY
is_synthetic: true
issuer: "DemoBank (ngân hàng giả lập phục vụ đồ án)"
version: "1.0"
pillar:
  - LEGAL
  - COLLATERAL
stages:
  - S9
  - S10
effective_date: "2026-01-01"
status: EFFECTIVE
related_docs:
  - L06_ND21_ND99_TSBD_extract
  - L01_TT39_cho_vay
  - L03_Luat_DN_2020_extract
  - P01_DemoBank_Credit_Policy
---

# DemoBank — Chính sách tài sản bảo đảm v1.0

> [!IMPORTANT]
> **ĐÂY LÀ CHÍNH SÁCH GIẢ LẬP (SYNTHETIC).** Tỷ lệ cho vay, thời hạn định giá và điều kiện trong file này do dự án tự thiết kế theo thông lệ thị trường, **không phải** chính sách của ngân hàng thực tế.
> Trích dẫn dạng: `[P02 · POL-COL-xxx · SYNTHETIC]`. Quy định pháp luật về bảo đảm xem `L06_ND21_ND99_TSBD_extract`.

## §0. Nguyên tắc chung

| Mã | Quy tắc | Loại |
|---|---|---|
| POL-COL-001 | TSBĐ là **nguồn trả nợ thứ cấp**. Không phê duyệt khoản vay chỉ vì TSBĐ đủ giá trị khi phương án/nguồn trả nợ chính không khả thi (xem P01 POL-REP-004). | KO |
| POL-COL-002 | Giá trị dùng để tính hạn mức là **Giá trị được chấp nhận** = Giá trị định giá của DemoBank (hoặc đơn vị thẩm định giá trong danh sách DemoBank chấp thuận) × Tỷ lệ cho vay tối đa (LTV) tại §1. **Không dùng giá khách hàng tự kê khai.** | KO |
| POL-COL-003 | Tổng dư nợ được bảo đảm bởi một nhóm TSBĐ ≤ Tổng giá trị được chấp nhận của nhóm TSBĐ đó. | HARD |
| POL-COL-004 | Tài sản phải thuộc quyền sở hữu/sử dụng hợp pháp của bên bảo đảm, được phép giao dịch, không có tranh chấp, không bị kê biên/phong tỏa, không đang bảo đảm cho nghĩa vụ khác (trừ trường hợp bảo đảm nhiều nghĩa vụ được DemoBank chấp thuận và DemoBank có thứ tự ưu tiên thứ nhất). | KO |
| POL-COL-005 | Phân biệt rõ 3 loại giá trị trong hồ sơ: **Giá khách hàng nêu** · **Giá định giá** · **Giá trị được chấp nhận**. Analyst ghi nhận và chất vấn chênh lệch; không tự thay chức năng định giá/pháp chế. | HARD |

---

## §1. Bảng tỷ lệ cho vay tối đa (LTV) theo loại TSBĐ

> LTV = Dư nợ tối đa ÷ Giá trị định giá. Áp dụng cho tổng nghĩa vụ (gốc) được bảo đảm bởi tài sản.

### §1.1. Tài sản tài chính

| Mã | Loại tài sản | LTV tối đa | Ghi chú |
|---|---|:---:|---|
| COL-FIN-01 | Tiền gửi/thẻ tiết kiệm/chứng chỉ tiền gửi **do DemoBank phát hành**, cùng loại tiền với khoản vay | **95%** | Phong tỏa toàn bộ thời hạn vay; kỳ hạn tiền gửi ≥ kỳ hạn vay hoặc có cam kết tái tục. |
| COL-FIN-02 | Tiền gửi/GTCG do DemoBank phát hành, **khác loại tiền** với khoản vay | **85%** | Theo dõi tỷ giá hàng tháng. |
| COL-FIN-03 | Trái phiếu Chính phủ, tín phiếu NHNN | **90%** | Theo mệnh giá hoặc giá thị trường, lấy số thấp hơn. |
| COL-FIN-04 | GTCG do TCTD khác phát hành (trong danh sách DemoBank chấp thuận) | **80%** | Phải có xác nhận phong tỏa của TCTD phát hành. |
| COL-FIN-05 | Cổ phiếu niêm yết HOSE thuộc rổ VN30 | **50%** | Định giá theo giá đóng cửa bình quân 10 phiên; tỷ lệ cảnh báo/xử lý theo §3.3. |
| COL-FIN-06 | Cổ phiếu niêm yết khác (HOSE/HNX ngoài VN30) | **40%** | Không nhận cổ phiếu bị cảnh báo/kiểm soát/hạn chế giao dịch. |
| COL-FIN-07 | Cổ phiếu chưa niêm yết, UPCoM, phần vốn góp | **Không nhận** | Chỉ nhận làm tài sản bảo đảm bổ sung (không tính giá trị). |
| COL-FIN-08 | Cổ phiếu do chính bên vay hoặc DemoBank phát hành | **Không nhận** | KO. |

### §1.2. Bất động sản

| Mã | Loại tài sản | LTV tối đa | Ghi chú |
|---|---|:---:|---|
| COL-RE-01 | Nhà ở, đất ở có GCN (sổ đỏ/sổ hồng) tại đô thị loại I, đặc biệt | **70%** | Mặt tiền/hẻm ô tô; tài sản đã hoàn công. |
| COL-RE-02 | Nhà ở, đất ở có GCN tại khu vực khác | **60%** | |
| COL-RE-03 | Căn hộ chung cư có GCN | **65%** | Thời hạn sở hữu còn lại ≥ thời hạn vay + 5 năm (nếu có thời hạn). |
| COL-RE-04 | Đất nông nghiệp, đất trống chưa xây dựng | **50%** | Ngành Thận trọng (P01 §7.1) → 40%. |
| COL-RE-05 | Quyền sử dụng đất dự án/đất thương mại dịch vụ đã nộp tiền sử dụng đất một lần | **50%** | Dự án phải có quyết định giao/cho thuê đất, đủ pháp lý theo luật. |
| COL-RE-06 | Nhà xưởng, kho bãi, công trình trên **đất thuê trả tiền một lần** (kèm quyền sử dụng đất thuê) | **50%** | Thời hạn thuê còn lại ≥ thời hạn vay + 3 năm. |
| COL-RE-07 | Nhà xưởng, công trình trên **đất thuê trả tiền hàng năm** (chỉ tài sản gắn liền với đất) | **40%** | Không định giá quyền thuê đất; phải có chấp thuận của bên cho thuê (KCN) nếu hợp đồng thuê yêu cầu. |
| COL-RE-08 | BĐS hình thành trong tương lai (nhà ở dự án) | **50%** | Chủ đầu tư phải có văn bản đủ điều kiện bán nhà hình thành trong tương lai; có thỏa thuận ba bên. |
| COL-RE-09 | Dự án BĐS đang xây dựng (tài sản hình thành từ vốn vay) | **40%** | Định giá theo khối lượng hoàn thành có nghiệm thu; giải ngân theo tiến độ. |

### §1.3. Động sản và tài sản lưu động

| Mã | Loại tài sản | LTV tối đa | Ghi chú |
|---|---|:---:|---|
| COL-MOV-01 | Máy móc thiết bị **mới 100%**, thông dụng | **60%** | Có hóa đơn, tờ khai hải quan (nếu nhập khẩu), hợp đồng mua bán. |
| COL-MOV-02 | Máy móc thiết bị đã qua sử dụng, thông dụng | **40%** | Tuổi đời còn lại ≥ thời hạn vay + 2 năm. |
| COL-MOV-03 | Máy móc thiết bị chuyên dùng, dây chuyền đồng bộ khó tháo dời | **30%** | Thanh khoản thấp; ưu tiên kèm TSBĐ khác. |
| COL-MOV-04 | Phương tiện vận tải đường bộ mới (ô tô, xe tải) | **70%** | Có đăng ký xe; bảo hiểm vật chất thụ hưởng DemoBank. |
| COL-MOV-05 | Phương tiện vận tải đường bộ đã qua sử dụng | **50%** | Tuổi xe ≤ 5 năm tại ngày nhận bảo đảm. |
| COL-MOV-06 | Tàu biển, tàu thủy nội địa | **50%** | Ngành Thận trọng; bắt buộc đăng ký tại cơ quan đăng ký tàu. |
| COL-MOV-07 | Hàng tồn kho luân chuyển (nguyên vật liệu, thành phẩm thông dụng) | **50%** | Chỉ nhận nếu có kho riêng biệt, kiểm kê định kỳ, có biện pháp giám sát (kho do DemoBank/đơn vị thứ ba quản lý → tối đa 60%). Không nhận hàng dễ hư hỏng, hàng thời trang. |
| COL-MOV-08 | Quyền đòi nợ/khoản phải thu từ hợp đồng | **50%** | Bên mua có xếp hạng tốt; hợp đồng không cấm chuyển nhượng; bên mua cam kết thanh toán vào tài khoản tại DemoBank; tuổi nợ ≤ 90 ngày. |
| COL-MOV-09 | Quyền tài sản phát sinh từ hợp đồng thi công/cung ứng đã ký với chủ đầu tư là cơ quan nhà nước/DN nhà nước | **60%** | Chủ đầu tư xác nhận chuyển tiền thanh toán về DemoBank. |

### §1.4. Bảo lãnh của bên thứ ba
| Mã | Loại | Chính sách |
|---|---|---|
| COL-GUA-01 | Bảo lãnh thanh toán của TCTD khác (trong danh sách chấp thuận) | Tính **100%** giá trị bảo lãnh. |
| COL-GUA-02 | Bảo lãnh của công ty mẹ/cá nhân chủ sở hữu | **Không tính** vào giá trị TSBĐ; chỉ được ghi nhận là biện pháp giảm thiểu rủi ro (mitigant). Phải thẩm định năng lực tài chính bên bảo lãnh và thủ tục chấp thuận giao dịch với người có liên quan (Luật DN). |

### §1.5. Điều chỉnh LTV
- Tài sản hình thành từ vốn vay: LTV = LTV của loại tài sản tương ứng **trừ 10 điểm %**.
- Tài sản thuộc ngành **Thận trọng** hoặc ở địa bàn có biến động giá > 20%/năm: **trừ 10 điểm %**.
- Tài sản đứng tên **bên thứ ba** (không phải bên vay): **trừ 5 điểm %**, trừ COL-FIN-01 đến COL-FIN-04.
- Các điều chỉnh cộng dồn, nhưng LTV sau điều chỉnh không thấp hơn 20%; nếu thấp hơn → không nhận làm TSBĐ chính.

---

## §2. Định giá tài sản bảo đảm

### §2.1. Đơn vị định giá
| Mã | Quy tắc | Loại |
|---|---|---|
| POL-VAL-001 | Định giá do bộ phận định giá độc lập của DemoBank thực hiện, hoặc do doanh nghiệp thẩm định giá trong danh sách DemoBank chấp thuận. RM/analyst **không** tự định giá. | HARD |
| POL-VAL-002 | TSBĐ có giá trị định giá > **50 tỷ đồng** hoặc tổng nhóm TSBĐ cho khách hàng > **100 tỷ đồng** → bắt buộc thuê doanh nghiệp thẩm định giá độc lập, đồng thời bộ phận định giá DemoBank thẩm định lại. | HARD |
| POL-VAL-003 | Chênh lệch giữa hai kết quả định giá > **15%** → lấy giá thấp hơn và giải trình. | HARD |

### §2.2. Thời hạn hiệu lực của chứng thư/kết quả định giá

| Loại tài sản | Hiệu lực tối đa tính đến ngày trình phê duyệt | Tần suất định giá lại trong thời hạn vay |
|---|:---:|:---:|
| Tiền gửi, GTCG (COL-FIN-01 đến 04) | Theo số dư/xác nhận phong tỏa tại ngày trình | Khi tái tục/đáo hạn |
| Cổ phiếu niêm yết (COL-FIN-05, 06) | **5 ngày làm việc** | Hàng ngày (theo dõi tự động) |
| Bất động sản (COL-RE-01 đến 07) | **6 tháng** | **12 tháng/lần** (6 tháng/lần với ngành Thận trọng) |
| BĐS hình thành trong tương lai / đang xây dựng (COL-RE-08, 09) | **6 tháng** | Theo từng giai đoạn nghiệm thu, tối thiểu 6 tháng/lần |
| Máy móc thiết bị, phương tiện vận tải | **6 tháng** | **12 tháng/lần** |
| Tàu biển, tàu thủy | **6 tháng** | **6 tháng/lần** |
| Hàng tồn kho | **1 tháng** | **Hàng tháng** (báo cáo tồn kho) + kiểm kê thực tế **quý** |
| Quyền đòi nợ/khoản phải thu | **1 tháng** | **Hàng tháng** (báo cáo tuổi nợ) |

| Mã | Quy tắc | Loại |
|---|---|---|
| POL-VAL-004 | Chứng thư định giá hết hiệu lực tại ngày trình phê duyệt → định giá lại trước khi trình. | HARD |
| POL-VAL-005 | Kết quả định giá lại giảm làm LTV thực tế vượt LTV tối đa **> 5 điểm %** → khách hàng phải bổ sung TSBĐ hoặc trả bớt nợ trong **30 ngày**. | HARD |

---

## §3. Thẩm định pháp lý tài sản bảo đảm (S9)

### §3.1. Checklist pháp lý
| Mã | Nội dung kiểm tra | Loại |
|---|---|---|
| POL-CLG-001 | Bản gốc GCN/giấy đăng ký/giấy chứng nhận quyền sở hữu; thông tin chủ sở hữu khớp với bên bảo đảm. | KO |
| POL-CLG-002 | Kết quả tra cứu thông tin giao dịch bảo đảm tại cơ quan đăng ký (Trung tâm đăng ký giao dịch, tài sản/Văn phòng đăng ký đất đai) xác nhận tài sản **không đang thế chấp** cho bên khác, hoặc DemoBank có thứ tự ưu tiên thứ nhất. | KO |
| POL-CLG-003 | Tài sản thuộc sở hữu chung (vợ chồng, đồng sở hữu) → có văn bản đồng ý của **tất cả** đồng sở hữu. | KO |
| POL-CLG-004 | Bên bảo đảm là doanh nghiệp → có nghị quyết/quyết định của cấp thẩm quyền về việc dùng tài sản bảo đảm (đối chiếu ngưỡng ≥ 35%/50% tổng tài sản theo Luật DN, xem P01 POL-LEG-002). | HARD |
| POL-CLG-005 | Bên bảo đảm là bên thứ ba có quan hệ liên quan với bên vay → kiểm tra thủ tục chấp thuận giao dịch với người có liên quan (Luật DN Điều 67, 167). | HARD |
| POL-CLG-006 | Hiện trạng thực tế (diện tích, kết cấu, vị trí) khớp với hồ sơ pháp lý; chênh lệch diện tích > **5%** hoặc có công trình xây dựng chưa được ghi nhận → yêu cầu cập nhật biến động hoặc chỉ định giá phần hợp pháp. | HARD |
| POL-CLG-007 | Tài sản không nằm trong quy hoạch giải tỏa, không có quyết định thu hồi đất, không bị kê biên thi hành án. | KO |
| POL-CLG-008 | Tài sản đang cho thuê → có hợp đồng thuê, đánh giá ảnh hưởng của bên thuê tới khả năng xử lý tài sản. | SOFT |

### §3.2. Bảo hiểm
| Mã | Quy tắc | Loại |
|---|---|---|
| POL-INS-001 | Nhà xưởng, công trình, máy móc thiết bị, phương tiện vận tải, tàu, hàng tồn kho → bắt buộc mua bảo hiểm tài sản với số tiền bảo hiểm ≥ dư nợ được bảo đảm hoặc ≥ giá trị định giá (lấy số nhỏ hơn); **DemoBank là người thụ hưởng thứ nhất**. | HARD |
| POL-INS-002 | Thời hạn hợp đồng bảo hiểm còn lại ≥ **3 tháng** tại ngày giải ngân và phải tái tục liên tục trong suốt thời hạn vay. | HARD |

### §3.3. Theo dõi tài sản tài chính (cổ phiếu)
| Ngưỡng LTV thực tế | Hành động |
|---|---|
| ≤ LTV tối đa | Bình thường |
| > LTV tối đa + 10 điểm % (Ngưỡng cảnh báo) | Thông báo khách hàng bổ sung tài sản/trả nợ trong **3 ngày làm việc** |
| > LTV tối đa + 20 điểm % (Ngưỡng xử lý) | DemoBank có quyền bán cổ phiếu để thu hồi nợ theo hợp đồng bảo đảm |

---

## §4. Điều kiện tiên quyết trước giải ngân (Conditions Precedent)

> Điều kiện này được analyst đưa vào mục **Covenants/Conditions** của Credit Proposal (P01 POL-COV-001). Analyst chỉ kiến nghị; việc kiểm tra hoàn thành thuộc Credit Admin/Operations.

| Mã | Điều kiện | Áp dụng cho | Loại |
|---|---|---|---|
| POL-CP-001 | Hợp đồng bảo đảm đã ký đúng thẩm quyền (người đại diện/được ủy quyền hợp lệ của bên bảo đảm). | Mọi TSBĐ | KO |
| POL-CP-002 | Hợp đồng thế chấp **quyền sử dụng đất, tài sản gắn liền với đất** đã được **công chứng/chứng thực**. | COL-RE-01 đến 09 | KO |
| POL-CP-003 | Đã **đăng ký biện pháp bảo đảm** tại cơ quan có thẩm quyền đối với các trường hợp bắt buộc đăng ký theo `L06_ND21_ND99_TSBD_extract` (thế chấp QSDĐ, tài sản gắn liền với đất, tàu bay, tàu biển) và có kết quả đăng ký. | COL-RE-*, COL-MOV-06 | KO |
| POL-CP-004 | Đã đăng ký biện pháp bảo đảm (để có hiệu lực đối kháng với người thứ ba) đối với động sản có giá trị > **1 tỷ đồng**, phương tiện vận tải, hàng tồn kho, quyền đòi nợ. | COL-MOV-01 đến 05, 07 đến 09 | HARD |
| POL-CP-005 | DemoBank đã nhận và lưu kho **bản gốc** giấy tờ sở hữu (GCN, đăng ký xe, chứng nhận tàu, sổ tiết kiệm...). | Tài sản có giấy chứng nhận sở hữu | KO |
| POL-CP-006 | Đã có văn bản phong tỏa tài khoản/tiền gửi/GTCG; với GTCG của TCTD khác → có xác nhận phong tỏa của tổ chức phát hành. | COL-FIN-01 đến 04 | KO |
| POL-CP-007 | Đã chuyển cổ phiếu vào tài khoản lưu ký/phong tỏa theo chỉ định của DemoBank. | COL-FIN-05, 06 | KO |
| POL-CP-008 | Hợp đồng bảo hiểm thỏa mãn POL-INS-001, POL-INS-002. | Theo POL-INS-001 | HARD |
| POL-CP-009 | Với BĐS hình thành trong tương lai: đã ký thỏa thuận ba bên (DemoBank – chủ đầu tư – khách hàng) và chủ đầu tư xác nhận chưa thế chấp dự án/căn hộ cho bên khác. | COL-RE-08 | KO |
| POL-CP-010 | Với quyền đòi nợ: đã gửi thông báo và có xác nhận của bên có nghĩa vụ thanh toán về việc chuyển tiền vào tài khoản tại DemoBank. | COL-MOV-08, 09 | HARD |
| POL-CP-011 | Chứng thư định giá còn hiệu lực theo §2.2 tại ngày giải ngân đầu tiên. | Mọi TSBĐ cần định giá | HARD |

---

## §5. Hướng dẫn Agent sử dụng file này

- Khi tính giá trị được chấp nhận, ghi rõ: `Giá định giá (nguồn, ngày) × LTV (mã COL-xxx, điều chỉnh §1.5) = Giá trị được chấp nhận`.
- Nếu loại tài sản không có trong §1 → trả `RULE_UNVERIFIED` và đề nghị chuyển bộ phận định giá/Khối QLRR; **không tự gán LTV**.
- Nếu thiếu chứng thư định giá hoặc chứng thư hết hiệu lực → `PENDING_DOCUMENT` (mã hồ sơ C02).
- Thiếu điều kiện tại §4 không làm "fail" hồ sơ: ghi vào danh sách **điều kiện trước giải ngân** của proposal, trừ khi đó là vấn đề KO về quyền sở hữu/tranh chấp (§0, §3.1).
