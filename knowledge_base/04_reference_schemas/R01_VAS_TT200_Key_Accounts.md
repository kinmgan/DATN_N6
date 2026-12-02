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

> **Mục đích:** Giúp Agent đọc hiểu đúng ý nghĩa kế toán khi bóc tách Bảng cân đối kế toán, Thuyết minh BCTC và Sổ chi tiết tài khoản (F03). *(Với doanh nghiệp vừa và nhỏ áp dụng TT 133/2016/TT-BTC, ghi chú ánh xạ tương đương nếu có khác biệt).*

## 1. Nhóm Tài sản ngắn hạn (Loại 1)

| Số hiệu TK | Tên tài khoản | Bản chất / Số dư thông thường | Điểm Credit Analyst cần soi khi thẩm định |
|---|---|---|---|
| **111** | Tiền mặt | Dư Nợ | Tồn quỹ tiền mặt quá lớn bất thường → nghi ngờ góp vốn ảo, rút tiền cho cổ đông mượn không hóa đơn |
| **112** | Tiền gửi ngân hàng | Dư Nợ | Đối chiếu trực tiếp với xác nhận số dư / sao kê ngân hàng (F04) |
| **131** | Phải thu của khách hàng | Lưỡng tính (Nợ: phải thu; Có: khách trả trước) | Soi tuổi nợ (aging), nợ quá hạn, trích lập dự phòng (TK 2293), phải thu bên liên quan |
| **136** | Phải thu nội bộ | Dư Nợ | <!-- Điền thêm bản chất & điểm cần soi --> |
| **138** | Phải thu khác | Dư Nợ | Phình to bất thường → có thể chứa khoản tạm ứng cho cổ đông/bên liên quan, tài sản thiếu chờ xử lý |
| **152–156** | Hàng tồn kho (NVL, CCDC, Chi phí SXKD dở dang, Thành phẩm, Hàng hóa) | Dư Nợ | Soi tồn kho chậm luân chuyển, dự phòng giảm giá (TK 2294), TK 154 (dở dang) trong ngành xây lắp |

## 2. Nhóm Tài sản dài hạn (Loại 2)

| Số hiệu TK | Tên tài khoản | Bản chất / Số dư thông thường | Điểm Credit Analyst cần soi khi thẩm định |
|---|---|---|---|
| **211** | Tài sản cố định hữu hình | Dư Nợ | Nguyên giá vs khấu hao lũy kế (TK 214), tài sản đang thế chấp ngân hàng |
| **241** | Xây dựng cơ bản dở dang | Dư Nợ | Chi phí dự án treo kéo dài nhiều năm không hoàn thành, đối chiếu tiến độ thực tế |

## 3. Nhóm Nợ phải trả (Loại 3)

| Số hiệu TK | Tên tài khoản | Bản chất / Số dư thông thường | Điểm Credit Analyst cần soi khi thẩm định |
|---|---|---|---|
| **331** | Phải trả cho người bán | Lưỡng tính (Có: phải trả; Nợ: trả trước cho người bán) | Dư Nợ lớn bất thường → kiểm tra có phải dòng tiền rút ra ngoài hay ứng trước hợp đồng thật |
| **336** | Phải trả nội bộ | Dư Có | <!-- Điền thêm --> |
| **338** | Phải trả, phải nộp khác | Dư Có | Kiểm tra các khoản vay mượn cá nhân/cổ đông, bảo hiểm/thuế chậm nộp |
| **341** | Vay và nợ thuê tài chính | Dư Có | **Tài khoản cốt lõi cho S4:** tách ngắn hạn vs dài hạn đến hạn trả; đối chiếu trực tiếp với CIC & Core |

## 4. Nhóm Vốn chủ sở hữu (Loại 4)

| Số hiệu TK | Tên tài khoản | Bản chất / Số dư thông thường | Điểm Credit Analyst cần soi khi thẩm định |
|---|---|---|---|
| **411** | Vốn đầu tư của chủ sở hữu | Dư Có | Đối chiếu vốn thực góp trên BCTC vs vốn điều lệ đăng ký trên ĐKKD |
| **421** | Lợi nhuận sau thuế chưa phân phối | Lưỡng tính (Có: lãi; Nợ: lỗ lũy kế) | Kiểm tra lỗ lũy kế ăn mòn vốn chủ sở hữu, chính sách chia cổ tức |

## 5. Nhóm Doanh thu & Chi phí trọng yếu (Loại 5–6)

| Số hiệu TK | Tên tài khoản | Điểm Credit Analyst cần soi khi thẩm định |
|---|---|---|
| **511** | Doanh thu bán hàng và cung cấp dịch vụ | Đối chiếu với tờ khai thuế GTGT (F02) và doanh số ghi có sao kê (F04) |
| **632** | Giá vốn hàng bán | Tính biên lợi nhuận gộp, kiểm tra biến động bất thường giữa các kỳ |
| **635** | Chi phí tài chính (trong đó có chi phí lãi vay) | Tính ICR, đối chiếu lãi suất bình quân thực trả với tổng dư nợ TK 341 để phát hiện nợ ẩn |

<!-- Bổ sung thêm TK 128, 221, 222, 228, 229, 333, 515 nếu cần khi thu thập -->
