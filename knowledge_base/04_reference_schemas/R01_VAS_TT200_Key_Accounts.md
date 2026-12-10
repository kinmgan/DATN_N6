---
doc_id: R01_VAS_TT200_Key_Accounts
title: "Bảng tra nhanh Tài khoản Kế toán trọng yếu theo Thông tư 200/2014/TT-BTC"
authority_level: REFERENCE_SCHEMA
pillar:
  - FINANCIAL
stages:
  - S6
effective_date: "2015-01-01"
status: EFFECTIVE
related_docs:
  - M03_Playbook_PhanTich_BCTC
  - P01_DemoBank_Credit_Policy
---

# R01 — Bảng tra nhanh Tài khoản Kế toán trọng yếu (TT 200/2014/TT-BTC)

> **Mục đích:** Giúp Analyst / Agent đọc hiểu chính xác bản chất kế toán khi bóc tách Bảng cân đối kế toán, Báo cáo KQKD, Thuyết minh BCTC (`F01`) và Sổ chi tiết tài khoản (`F03`). *(Với doanh nghiệp vừa và nhỏ lập BCTC theo Thông tư 133/2016/TT-BTC, xem bảng ánh xạ khác biệt ở Mục 6).*

---

## 1. Nhóm Tài sản ngắn hạn (Loại 1)

| Số hiệu TK | Tên tài khoản | Bản chất / Số dư thông thường | Điểm Credit Analyst cần soi khi thẩm định |
|---|---|---|---|
| **111** | Tiền mặt | Dư Nợ | Tồn quỹ tiền mặt quá lớn bất thường trong khi vẫn đi vay chịu lãi → nghi ngờ **góp vốn ảo** hoặc chủ doanh nghiệp rút tiền dùng riêng không chứng từ; không tính phần tồn quỹ bất thường vào đệm thanh khoản thực. |
| **112** | Tiền gửi ngân hàng | Dư Nợ | Đối chiếu trực tiếp với xác nhận số dư cuối kỳ và sao kê ngân hàng (`F04`, `X02`). |
| **128** | Đầu tư nắm giữ đến ngày đáo hạn | Dư Nợ (tiền gửi có kỳ hạn, trái phiếu...) | Kiểm tra Thuyết minh xem sổ tiết kiệm/tiền gửi có kỳ hạn đang tự do hay **đã bị phong tỏa làm TSBĐ** cho các khoản vay/bảo lãnh hiện hữu (nếu đã phong tỏa thì không được tính vào tiền sẵn sàng trả nợ tự do). |
| **131** | Phải thu của khách hàng | Lưỡng tính (Dư Nợ: phải thu khách hàng; Dư Có: người mua trả tiền trước) | Soi sổ tuổi nợ (`F03` — aging), nợ quá hạn > 90/180 ngày, mức độ tập trung Top khách hàng, tỷ trọng phải thu bên liên quan (`P01 · POL-FIN-003`) và mức trích lập dự phòng (`TK 2293`). Khi đọc BCĐKT, không bù trừ tự động dư Nợ và dư Có của hai khách hàng khác nhau. |
| **133** | Thuế GTGT được khấu trừ | Dư Nợ | Số dư treo lớn tăng liên tục qua nhiều năm cần kiểm tra hàng tồn kho chưa bán được, dự án đầu tư chưa vận hành hoặc hồ sơ hoàn thuế GTGT đang bị cơ quan thuế vướng mắc/tạm dừng. |
| **136** | Phải thu nội bộ | Dư Nợ | Ghi nhận các khoản phải thu giữa đơn vị cấp trên (trụ sở chính) với đơn vị trực thuộc không có tư cách pháp nhân hạch toán phụ thuộc. Trên BCTC toàn doanh nghiệp, các khoản nội bộ phải được đối chiếu khử trùng; nếu treo lớn bất thường cần kiểm tra luân chuyển vốn nội bộ chi nhánh. |
| **138** | Phải thu khác | Dư Nợ (`1381`: TS thiếu chờ xử lý; `1388`: phải thu khác) | **Tài khoản nhạy cảm bậc nhất:** nếu phình to bất thường → soi sổ chi tiết `F03` xem có chứa khoản cho cổ đông/bên liên quan mượn tiền không lãi, chi phí vượt định mức treo lại chưa hạch toán vào lỗ, hay tài sản kho thất thoát chờ xử lý. |
| **141** | Tạm ứng | Dư Nợ | Tạm ứng cho nhân viên/ban giám đốc đi công tác, mua hàng. Nếu số dư hàng tỷ đồng kéo dài qua năm tài chính → dấu hiệu rút tiền mặt ra ngoài doanh nghiệp dưới danh nghĩa tạm ứng nội bộ. |
| **152–156** | Hàng tồn kho (`152`: NVL; `153`: CCDC; `154`: Chi phí SXKD dở dang; `155`: Thành phẩm; `156`: Hàng hóa) | Dư Nợ | Đối chiếu vòng quay tồn kho (`DIO`), biên bản kiểm kê thực địa (`X04`) và dự phòng giảm giá (`TK 2294`). Riêng ngành xây lắp, `TK 154` lớn kéo dài phản ánh công trình chưa được chủ đầu tư nghiệm thu hoặc đội chi phí lỗ treo chưa kết chuyển giá vốn. |

---

## 2. Nhóm Tài sản dài hạn (Loại 2)

| Số hiệu TK | Tên tài khoản | Bản chất / Số dư thông thường | Điểm Credit Analyst cần soi khi thẩm định |
|---|---|---|---|
| **211 / 213** | TSCĐ hữu hình (`211`) & TSCĐ vô hình (`213`, gồm quyền sử dụng đất lâu dài/trả tiền 1 lần) | Dư Nợ (theo nguyên giá) | Kiểm tra danh mục tài sản cốt lõi tạo năng lực sản xuất (`S5`), tài sản nào đã thế chấp ngân hàng (Thuyết minh `TK 211/341`), quy mô đầu tư mới trong kỳ có khớp dòng tiền đầu tư (`LCTT`) không. |
| **214** | Hao mòn tài sản cố định | Dư Có (trình bày ghi âm bên Tài sản trên BCĐKT) | Tỷ lệ `Hao mòn lũy kế ÷ Nguyên giá` quá cao (> 80%) báo hiệu máy móc thiết bị đã cũ kỹ, sắp cần CAPEX thay thế lớn; kiểm tra doanh nghiệp có thay đổi chính sách khấu hao để làm đẹp lợi nhuận không. |
| **221 / 222 / 228** | Đầu tư vào công ty con (`221`), công ty liên doanh liên kết (`222`), đầu tư góp vốn vào đơn vị khác (`228`) | Dư Nợ | Đầu mối bắt buộc để truy vết sơ đồ nhóm công ty `entity_map_at_T` (`S3` — `M01 §2`). Kiểm tra doanh nghiệp có dùng vốn lưu động ngắn hạn đi góp vốn đầu tư tài chính dài hạn vào công ty sân sau hay không (`POL-FIN-007`). |
| **229** | Dự phòng tổn thất tài sản (`2291`: chứng khoán; `2292`: đầu tư TC dài hạn; `2293`: phải thu khó đòi; `2294`: giảm giá tồn kho) | Dư Có (ghi âm bên Tài sản trên BCĐKT) | Đối chiếu sổ tuổi nợ quá hạn/tồn kho chậm luân chuyển (`F03`) với số dư `TK 2293, 2294`. Doanh nghiệp có nợ quá hạn lớn nhưng `TK 2293 = 0` nghĩa là đang **trích thiếu dự phòng**, lợi nhuận thực chất thấp hơn số báo cáo. |
| **241** | Xây dựng cơ bản dở dang | Dư Nợ | Chi phí đầu tư mua sắm TSCĐ/xây dựng dự án chưa hoàn thành bàn giao. Nếu treo nhiều năm không biến động hoặc đội vốn liên tục → kiểm tra dự án đình trệ, vướng pháp lý (`B04`, `X04`). |

---

## 3. Nhóm Nợ phải trả (Loại 3)

| Số hiệu TK | Tên tài khoản | Bản chất / Số dư thông thường | Điểm Credit Analyst cần soi khi thẩm định |
|---|---|---|---|
| **331** | Phải trả cho người bán | Lưỡng tính (Dư Có: nợ nhà cung cấp; Dư Nợ: trả trước cho người bán) | *Dư Có* tăng vọt kèm `DPO` kéo dài → kiểm tra được nhà cung cấp cho trả chậm hay đang mất khả năng thanh toán. *Dư Nợ* (ứng trước người bán) lớn bất thường → kiểm tra hợp đồng mua sắm thật hay chuyển tiền ra ngoài cho bên liên quan. |
| **333** | Thuế và các khoản phải nộp Nhà nước | Dư Có (nếu nộp thừa có thể dư Nợ trình bày bên Tài sản) | Kiểm tra số dư nợ thuế quá hạn, tiền phạt chậm nộp thuế trên Thuyết minh và tờ khai quyết toán thuế (`F02`) — nợ thuế cưỡng chế hóa đơn sẽ làm tê liệt hoạt động kinh doanh. |
| **336** | Phải trả nội bộ | Dư Có | Phản ánh nghĩa vụ phải trả về vốn, chi hộ, thu hộ giữa doanh nghiệp với các chi nhánh/đơn vị hạch toán phụ thuộc. Cần tách rõ với công nợ vay mượn giữa các pháp nhân độc lập trong cùng tập đoàn (vốn phải hạch toán ở `TK 338/341` và thuyết minh bên liên quan). |
| **338** | Phải trả, phải nộp khác (`3383`: BHXH; `3387`: doanh thu chưa thực hiện; `3388`: phải trả khác) | Dư Có | Nợ BHXH (`3383`) kéo dài là dấu hiệu doanh nghiệp thiếu hụt dòng tiền nghiêm trọng. `TK 3388` lớn cần bóc chi tiết xem có ẩn các khoản **vay mượn cá nhân/cổ đông/bên liên quan** không muốn đưa lên `TK 341` hay không. |
| **341** | Vay và nợ thuê tài chính | Dư Có (tách Ngắn hạn và Dài hạn trên BCĐKT, kèm phần nợ dài hạn đến hạn trả trong 12 tháng tới) | **Tài khoản trung tâm của bước `S4` & `S6`:** đối chiếu từng chủ nợ trên Thuyết minh với CIC (`X01`), Core (`X02`) và Bảng kê (`F03`); lấy phần *nợ dài hạn đến hạn trả* đưa vào mẫu số tính `DSCR`. |
| **343** | Trái phiếu phát hành | Dư Có | Nếu doanh nghiệp có phát hành trái phiếu riêng lẻ/đại chúng: kiểm tra kỳ đáo hạn gốc, lãi suất coupon, tài sản bảo đảm và điều khoản mua lại trước hạn để cộng đầy đủ vào tổng nợ vay chịu lãi (`Debt/EBITDA`) và dòng tiền trả nợ (`S8`). |

---

## 4. Nhóm Vốn chủ sở hữu (Loại 4)

| Số hiệu TK | Tên tài khoản | Bản chất / Số dư thông thường | Điểm Credit Analyst cần soi khi thẩm định |
|---|---|---|---|
| **411** | Vốn đầu tư của chủ sở hữu (`4111`: vốn góp; `4112`: thặng dư vốn cổ phần) | Dư Có | Đối chiếu vốn thực góp trên `TK 4111` với vốn điều lệ đăng ký trên ĐKKD (`L01`). Nếu mới tăng vốn trong 6 tháng gần nhất → kiểm tra sao kê/biên bản góp vốn theo `P01 · POL-LEG-006` và dấu hiệu đối ứng tăng ảo ở `TK 111 / 138`. |
| **421** | Lợi nhuận sau thuế chưa phân phối (`4211`: năm trước; `4212`: năm nay) | Lưỡng tính (Dư Có: lãi tích lũy; Dư Nợ: lỗ lũy kế, trình bày số âm) | Kiểm tra lỗ lũy kế ăn mòn vốn góp làm `Tổng VCSH ≤ 0` (`P01 · POL-CUS-004` — KO); kiểm tra doanh nghiệp có rút tiền chia cổ tức vượt quá khả năng tạo tiền hay không (`P01 · POL-COV-006`). |

---

## 5. Nhóm Doanh thu & Chi phí trọng yếu (Loại 5–8)

| Số hiệu TK | Tên tài khoản | Điểm Credit Analyst cần soi khi thẩm định |
|---|---|---|
| **511 & 521** | Doanh thu bán hàng và cung cấp dịch vụ (`511`) & Các khoản giảm trừ doanh thu (`521`) | `Doanh thu thuần = TK 511 − TK 521`. Đối chiếu với tờ khai thuế GTGT/TNDN (`F02`), doanh số ghi có thuần trên sao kê (`F04`) và tỷ trọng doanh thu từ bên liên quan (`P01 · POL-FIN-003, 004, 005`). Khoản hàng bán bị trả lại (`5212`) tăng đột biến cuối năm sau/đầu năm mới là dấu hiệu đẩy doanh thu ảo cuối kỳ. |
| **515** | Doanh thu hoạt động tài chính | Gồm lãi tiền gửi, lãi cho vay, cổ tức được chia, lãi tỷ giá, lãi bán khoản đầu tư. Nếu `TK 515` lớn bất thường làm doanh nghiệp thoát lỗ → bóc tách phần thu nhập một lần không lặp lại để chuẩn hóa `Core EBITDA`. |
| **632** | Giá vốn hàng bán | Tính biên lợi nhuận gộp (`Gross Margin`), kiểm tra tính nhất quán với giá nguyên liệu đầu vào và mức trích lập/hoàn nhập dự phòng giảm giá tồn kho. |
| **635** | Chi phí tài chính *(trong đó tách riêng dòng **Chi phí lãi vay** trên KQKD)* | Dùng dòng *Chi phí lãi vay* để tính `EBITDA`, `ICR` và `DSCR`. Thực hiện phép kiểm chéo: $\text{Lãi suất vay ẩn bình quân} = \dfrac{\text{Chi phí lãi vay trong năm}}{\text{Dư nợ vay chịu lãi bình quân}}$ — nếu tỷ lệ này cao hoặc thấp phi lý so với mặt bằng lãi suất thị trường, phải kiểm tra nợ vay ẩn ngoài kỳ khóa sổ hoặc vốn hóa lãi vay vào `TK 241`. |
| **641 & 642** | Chi phí bán hàng (`641`) & Chi phí quản lý doanh nghiệp (`642`) | Kiểm tra tốc độ tăng định phí so với doanh thu; soi khoản trích lập dự phòng phải thu khó đòi hạch toán trong `TK 642` và khấu hao TSCĐ nằm trong chi phí hoạt động khi tính `CP_SXKD` tại `M04 §2.1`. |
| **711 & 811** | Thu nhập khác (`711`) & Chi phí khác (`811`) | `TK 711` chứa lãi thanh lý TSCĐ, tiền bồi thường phạt hợp đồng; `TK 811` thường chứa **tiền phạt vi phạm hợp đồng, truy thu & phạt chậm nộp thuế, phạt hành chính môi trường** — bắt buộc đọc Thuyết minh khi `TK 811` phát sinh số lớn (`P01 · POL-ESG-002`). |

---

## 6. Ghi chú ánh xạ nhanh cho doanh nghiệp SME áp dụng Thông tư 133/2016/TT-BTC

Khi khách hàng là doanh nghiệp nhỏ và vừa lập BCTC theo TT 133 thay vì TT 200, Agent lưu ý các điểm gộp tài khoản sau để không đọc sót số liệu:
- **Dự phòng tổn thất tài sản:** TT 133 gộp chung vào `TK 229` (`2291, 2292, 2293, 2294` tương ứng, không có một số tiểu khoản phức tạp của tập đoàn).
- **Đầu tư tài chính dài hạn:** TT 133 gộp đầu tư góp vốn vào đơn vị khác trong `TK 228` (không tách riêng `TK 221` công ty con / `TK 222` liên doanh liên kết như TT 200) → vẫn phải đọc Thuyết minh tỷ lệ biểu quyết để vẽ `entity_map_at_T`.
- **Chi phí SXKD & Quản lý:** TT 133 không dùng các tài khoản chi phí sản xuất `621, 622, 627` mà tập hợp thẳng qua `TK 154`; đồng thời gộp Chi phí bán hàng và Chi phí QLDN vào chung **`TK 642`** (`6421`: chi phí bán hàng; `6422`: chi phí quản lý doanh nghiệp).
