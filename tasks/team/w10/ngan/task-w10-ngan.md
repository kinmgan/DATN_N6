- system test các UC còn lại
- sửa lại golden set và cách chấm điểm để có kết quả evaluation chính xác, so sánh và lựa chọn mô hình cuối cùng. -- Phải có lập luận ở đây
- Thuê GPU và đánh giá phương án demo
- Rà soát lại giao diện user: xem lại bố cục, rồi các thông tin trên màn hình vừa đủ, không nhét quá nhiều chữ. Tự đánh giá. Không sử dụng các từ ngữ kĩ thuật như indexed, ... Người dùng  không biết đến các khái niệm này. 

## Bổ sung phạm vi: Trang Tổng quan (Overview) hồ sơ

- Tính năng mới: trang **Tổng quan** cho mỗi hồ sơ (bot trả lời sẵn theo template do admin quản lý) và widget bôi đen để hỏi nhanh.
- Phạm vi: module backend `overview` mới (3 bảng, migration `0005`), worker sinh overview, trang Tổng quan ở `frontend/user-app`, trang quản lý template ở `frontend/admin-app`.
- Thay đổi tối thiểu ở module `conversation` (cờ `force_intent`, `use_history`, ẩn thread overview khỏi danh sách).
- Chi tiết và các phase: `note-local/plan/overview/overview-implementation-plan.md`.
