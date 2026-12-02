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

# M02 — Playbook Đối chiếu CIC & Tổng hợp Exposure (S4)

> **Lưu ý thẩm quyền (`METHODOLOGY`):** Hướng dẫn kỹ thuật đối chiếu dư nợ và chống cộng trùng; không tự đặt ngưỡng hạn mức hay quy định nhóm nợ (tham chiếu `L02`, `L04`, `P01`).

## 1. Quy trình đối chiếu chéo 4 nguồn dữ liệu dư nợ

<!-- Điền các bước đối chiếu:
- Bước 1: Chốt mốc thời gian (as-of date) của từng nguồn: CIC (X01) ↔ Core Banking (X02) ↔ Thuyết minh BCTC (F01) ↔ Bảng kê dư nợ tự khai (F03)
- Bước 2: Ghép đúng định danh pháp nhân (MST, CIF, mã CIC) — tách riêng từng pháp nhân trong nhóm liên quan (S3)
- Bước 3: Đối chiếu theo từng loại nghĩa vụ (vay ngắn hạn, vay trung dài hạn, bảo lãnh, L/C, trái phiếu)
- Bước 4: Điều chỉnh các sự kiện phát sinh giữa ngày BCTC và ngày CIC (giải ngân mới, tất toán, trả nợ gốc định kỳ)
-->

## 2. Quy tắc chống cộng trùng (Deduplication) & tách phạm vi

<!-- Điền các nguyên tắc dedup quan trọng:
- Hạn mức (Limit) vs Dư nợ đang dùng (Outstanding) vs Room chưa rút
- Không cộng trùng khoản vay nội bảng và cam kết bảo lãnh/L/C thuộc cùng 1 facility
- Tách bạch BCTC hợp nhất (có dư nợ công ty con và loại trừ nội bộ) vs BCTC riêng lẻ của bên vay
- Tách nợ của công ty con với nghĩa vụ bảo lãnh của công ty mẹ
-->

## 3. Phân loại trạng thái chênh lệch dư nợ

| Trạng thái | Điều kiện gán nhãn | Yêu cầu chứng cứ / hành động tiếp theo |
|---|---|---|
| `MATCHED` | Số liệu khớp giữa các nguồn sau khi quy về cùng as-of date và phạm vi | Ghi locator của các nguồn đối chiếu |
| `EXPLAINED_DIFFERENCE` | Có chênh lệch nhưng giải thích được bằng chứng từ (độ trễ CIC, giải ngân/tất toán sau ngày BCTC, tỷ giá...) | Đính kèm chứng từ giải thích |
| `UNEXPLAINED_DIFFERENCE` | Chênh lệch không giải thích được hoặc vượt ngưỡng `P01 · POL-EXP-002` | Yêu cầu khách hàng giải trình bằng chứng từ |
| `UNDISCLOSED_DEBT` | Khoản vay xuất hiện trên CIC nhưng khách hàng không kê khai trong bảng kê nợ / BCTC | Ghi rủi ro trung thực thông tin, kiểm tra mục đích & khả năng trả nợ |
| `NOT_OBSERVABLE` | Không có quyền tra cứu hoặc thiếu nguồn đối chiếu | Ghi rõ phạm vi chưa quan sát được |

## 4. Catalog Red Flags CIC & Exposure

<!-- Điền thêm các dấu hiệu cảnh báo từ giáo trình / thực tế:
- Lịch sử nợ nhóm 2 lặp lại nhiều lần, nợ cơ cấu
- Tăng dư nợ đột biến tại nhiều TCTD trong thời gian ngắn (dấu hiệu đảo nợ / thiếu thanh khoản)
- Quan hệ tín dụng dàn trải quá nhiều TCTD
- Dư nợ tại một công ty con/bên liên quan có dấu hiệu nợ xấu (rủi ro lây lan)
-->
