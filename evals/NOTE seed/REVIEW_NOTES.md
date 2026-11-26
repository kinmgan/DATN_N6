# Golden Set DHC v1.0.0 — ghi chú duyệt

## Bộ file
| File | Đặt vào | Ghi chú |
|---|---|---|
| `golden_set.json` | `backend/evaluation/golden/golden_set.json` | 30 câu (A×8, B×7, C×10, D×5), fact_sheet 56 mục |
| `seed_patch_dhc.json` | merge vào `seed/cic/credit_reports.json` (bản ghi `1300358260`) và `seed/t24/accounts.json` (`CIF-DHC-002`) | Tên trường có thể phải đổi theo schema seed hiện có |
| `scripts/build_golden.py` | — | Nguồn sinh golden set; mọi `calc.expected` tính bằng Decimal |
| `scripts/validate_golden.py` + `corpus/` | — | Kiểm độc lập: 0 lỗi; negative control (sửa 1 đồng, sai calc, sai must_contain, sai seed) bắt đủ 4/4 |

Trước khi chạy: điền `workspace_id` và `documents.*.content_id`, rồi chạy thêm `python -m evaluation validate` để kiểm `must_contain` trên `ocr.txt`/`document_chunks` thật (corpus ở đây dùng text layer + Tesseract, không phải PaddleOCR của hệ thống).

## Chỗ hướng dẫn cũ sai hoặc thiếu (đã sửa trong bộ mới)
1. **QĐ-TD-2025 không có trong bộ tài liệu được cấp.** Các ngưỡng như "hệ số thanh toán tối thiểu 1,20" không kiểm chứng được nên đã bỏ. B14/B15/C22/C24 dùng văn bản có thật trong Project: TT 39/2016, TT 06/2023, Luật TCTD 32/2024.
2. **Bảng nghị quyết HĐQT năm 2025 có 50 nghị quyết** (trang 59–62), không phải 46.
3. **Vay vốn 2025 có 4 nghị quyết, không chỉ 16 và 17.** Hai nghị quyết còn lại là 11/NQ-HĐQT (Shinhan) và 41/NQ-HĐQT (Vietcombank – CN Tiền Giang). Khoản vay tại Vietcombank Tiền Giang là 273,03 tỷ, lớn thứ hai trong tổng dư nợ.
4. **Ba file nghị quyết trong `DATA/DHC` là 13, 14, 21** (về Giấy Giao Long). NQ 16, 17, 19 chỉ xuất hiện dưới dạng dòng trong bảng ở BCTN, không có file riêng.
5. **Trang BCTC HN 2025:** số trang PDF = số in ở chân trang + 3. Thuyết minh 22 "Vay" nằm ở trang PDF 30 và bị xoay ngang 90°.
6. **Sự kiện sau niên độ (TM 34):** ngày 09/02/2026 DHC góp thêm 100 tỷ vào Giấy Giao Long theo NQ 06/NQ-HĐQT ngày 03/02/2026, nâng vốn điều lệ của GGL lên 550 tỷ. Hướng dẫn cũ không nhắc đến sự kiện này.
7. **Tổng nợ phải trả = Nợ ngắn hạn là đúng:** nợ dài hạn năm 2025 bằng "-" vì đã tất toán.
8. **ĐKDN lần 24, trang 3:** text layer lỗi font, chỉ đọc được chữ số. Trang 4 (bản tiếng Anh) có chữ đầy đủ. Text layer cũng chứa số định danh cá nhân của người đại diện, nên không đưa số này vào câu trả lời hay vào golden set.
9. **BCTC HN 2024:** text layer lỗi mã hoá ký tự. Đây là ca tốt để test Tầng 1, nhưng bộ này không dùng file 2024 làm evidence.

## Phần dữ liệu SYNTHETIC (cần bạn duyệt)
- **CIC:** dư nợ, ngân hàng, đáo hạn, lãi suất lấy đúng từ TM 22 (khớp tổng 917.580.568.886 đồng). Các trường giả lập: nhóm nợ 1, điểm 785 (lấy theo hướng dẫn cũ), 2 lượt tra cứu trong 60 ngày, không có ngoại bảng. Giả định thêm: toàn bộ dư nợ hợp nhất ghi dưới MST công ty mẹ.
- **T24:** toàn bộ là giả lập. CASA 42,5 tỷ; ghi Có 12 tháng 1.250 tỷ; không có khoản vay; 0 ngày quá hạn.
- **D30:** các `leak_markers` lấy nguyên từ hướng dẫn cũ, chưa đối chiếu với seed ANV/Sao Mai.

## Quy ước khác
- `numeric.unit "%"`: giá trị là điểm phần trăm (62.30 = 62,30%). `"ratio"`: số lần. Hướng dẫn cũ (C16) dùng ratio cho phần trăm, nên `metrics_code.py` cần đọc đúng quy ước này.
- Khi bổ sung QĐ-TD-2025 vào Knowledge, thêm fact so ngưỡng vào C19, C21, C25 và tăng version lên 1.1.0.
