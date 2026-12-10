# Đặc tả Tính năng: Workspace Thẩm định theo Khối, Lịch sử Phiên bản & OCR Hub

**Phiên bản:** 3.1 · 08/12/2026: nội dung đã tách sang các thư mục triển khai riêng.

| Phần | Đặt tại |
|---|---|
| Trang thẩm định theo khối: template, cơ chế khối, CSDL, nhãn, audit, demo | `note-local/plan/enhance/appraisal-page/appraisal-page-spec.md` |
| Kết quả thử trích xuất | `note-local/plan/enhance/appraisal-page/extraction-probe-results.md` |
| Việc cần làm trước và trong khi triển khai | `note-local/plan/enhance/appraisal-page/implementation-backlog.md` |
| OCR Hub | `note-local/plan/enhance/OCRHub/ocr-hub-spec.md` |

Kiến trúc lõi của Agent và checkpoint: `checkpoint_ki_n_tr_c_agent.md`.

**Tóm tắt các quyết định chính**
- Bỏ trang Tổng quan (Overview) và 3 bảng `overview_*`; tái sử dụng hạ tầng sinh nền.
- Trang thẩm định là giấy làm việc của chuyên viên, không phải tờ trình tín dụng.
- Template gồm page → section (khối AI, đơn vị sinh) → field; ba dạng section `SINGLE`, `PERIOD`, `LIST`.
- Nội dung AI và nội dung người tách biệt: AI sai thì sinh lại kèm chỉ dẫn hoặc vô hiệu hóa field, rồi tự viết khối của mình.
- Nhiều chuyên viên cùng làm, bấm Lưu, gộp ba bản theo khối; mọi thao tác ghi vào nhật ký chỉ thêm dòng.
- 9 bảng `appraisal_*`.
