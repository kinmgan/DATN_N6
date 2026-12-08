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

> **Lưu ý thẩm quyền (`METHODOLOGY`):** Chiết xuất công thức, logic phân tích và dấu hiệu bất thường từ giáo trình thẩm định tài chính doanh nghiệp. Ngưỡng chấm điểm tham chiếu tại `P01_DemoBank_Credit_Policy` (§5).

## 1. Bước kiểm tra vệ sinh dữ liệu BCTC trước khi tính toán

<!-- Điền checklist kiểm tra đầu vào F01:
- Đúng pháp nhân, đúng năm/kỳ so sánh, đơn vị tiền (đồng / triệu / tỷ)
- Phân biệt BCTC riêng lẻ vs hợp nhất; có hồi tố số liệu kỳ trước không
- Ý kiến kiểm toán (chấp nhận toàn phần / ngoại trừ / trái ngược / từ chối / nhấn mạnh)
- Kiểm tra cân đối cơ bản (Tổng Tài sản = Tổng Nguồn vốn; KQKD khớp LCTT & Thuyết minh)
-->

## 2. Bộ công thức phân tích tài chính chuẩn

### 2.1. Nhóm chỉ tiêu Thanh khoản
<!-- Current Ratio, Quick Ratio, Cash Ratio, Net Working Capital (VLĐ ròng) -->

### 2.2. Nhóm chỉ tiêu Đòn bẩy & Cấu trúc vốn
<!-- D/E, Debt/Assets, Debt/EBITDA, Nợ vay chịu lãi / VCSH -->

### 2.3. Nhóm chỉ tiêu Hiệu quả hoạt động & Chu kỳ tiền mặt (CCC)
<!-- Vòng quay phải thu (DSO), Vòng quay tồn kho (DIO), Vòng quay phải trả (DPO), CCC = DSO + DIO - DPO, Vòng quay VLĐ -->

### 2.4. Nhóm chỉ tiêu Khả năng sinh lời & Dòng tiền
<!-- Biên LNG (Gross Margin), Biên EBITDA, Biên LN ròng (ROS), ROA, ROE, CFO, CFO/LNST, ICR, DSCR -->

## 3. Quy trình đối chiếu BCTC ↔ Tờ khai thuế (F02) ↔ Sao kê ngân hàng (F04)

<!-- Điền logic đối chiếu chéo và phân biệt:
- Nguyên nhân chênh lệch HỢP LỆ (khác thời điểm ghi nhận doanh thu kế toán vs xuất hóa đơn VAT, doanh thu tài chính/khác không chịu VAT, thanh toán bù trừ công nợ, thu hộ/chuyển nội bộ trên sao kê...)
- Nguyên nhân chênh lệch BẤT THƯỜNG (khai khống doanh thu BCTC để vay vốn, giấu doanh thu ngoài sổ sách, dòng tiền không đi qua hệ thống ngân hàng...)
-->

## 4. Catalog Red Flags BCTC

| Mã | Dấu hiệu bất thường (Red Flag) | Chỉ tiêu / Tài khoản cần soi sâu | Câu hỏi cần chất vấn khách hàng |
|---|---|---|---|
| RF-FIN-01 | Doanh thu & lợi nhuận tăng nhưng CFO âm hoặc giảm mạnh | KQKD, LCTT, TK 131, 156 | <!-- Điền thêm --> |
| RF-FIN-02 | Phải thu khách hàng / Tồn kho tăng nhanh hơn nhiều so với tốc độ tăng doanh thu | DSO, DIO, sổ tuổi nợ (F03) | <!-- Điền thêm --> |
| RF-FIN-03 | Dùng nợ ngắn hạn tài trợ tài sản dài hạn (VLĐ ròng âm) | TSNH − NNH, TK 211, 241 | <!-- Điền thêm --> |
| RF-FIN-04 | Vốn chủ sở hữu âm, lỗ lũy kế lớn hoặc nghi ngờ góp vốn ảo (tiền mặt tồn quỹ quá lớn) | TK 111, 138, 411, 421 | <!-- Điền thêm --> |
| RF-FIN-05 | Giao dịch / công nợ với bên liên quan chiếm tỷ trọng lớn | Thuyết minh BCTC, TK 136, 336 | <!-- Điền thêm --> |
| RF-FIN-06 | Khoản phải thu khác (TK 138) / Trả trước cho người bán (TK 331 dư nợ) phình to bất thường | Sổ chi tiết F03 | <!-- Điền thêm --> |

<!-- Bổ sung thêm các Red Flags và lưu ý theo ngành (Thương mại, Sản xuất, Xây lắp) từ giáo trình -->
