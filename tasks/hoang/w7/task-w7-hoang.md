# Kế hoạch & Đặc tả Công việc Tuần 7 (Week 7 Task Specification)
**Phân hệ:** Quản trị viên (Admin Portal) & Luồng Xử lý Bất đồng bộ (ARQ Worker) — Nhánh `dev/hoang`  
**Mục tiêu chính:** Hoàn thiện luồng xử lý bất đồng bộ từ lúc khởi tạo Workspace (`CREATED`) sang sẵn sàng (`READY`) thông qua Worker, xây dựng cơ chế phản hồi & hiển thị tiến trình xử lý (progress) bên phía Admin Portal, và thiết lập cơ chế xử lý lỗi (error handling / retry / recovery) cho toàn bộ luồng bất đồng bộ.

---

## 1. Bối cảnh từ Tuần 6 & Mục tiêu Tuần 7

### 1.1. Hiện trạng sau Tuần 6
Ở Tuần 6, khi Quản trị viên tiếp nhận hồ sơ vay (`POST /api/v1/credit/applications/{application_id}/process`), hệ thống mới dừng lại ở:
1. Tạo bản ghi `Workspace` ở trạng thái `CREATED`, gán `WorkspaceAssignment` cho Chuyên viên và liên kết `SourceDocument`.
2. Đẩy gói tin bất đồng bộ `SyncDmsPayload` vào hàng đợi Redis/ARQ (`enqueue_job_payload`) rồi kết thúc request.
3. Chưa có cơ chế theo dõi sát sao việc Worker nhận task, thực thi từng bước (tải tài liệu DMS, lưu trữ, OCR/chunk/embed), báo cáo tiến độ về cho Backend/Admin, cũng như xử lý khi luồng ngầm gặp sự cố.

### 1.2. Mục tiêu Trọng tâm Tuần 7
Làm việc trực tiếp với tầng **Worker (`backend/app/workers/`)**, phối hợp với **Backend (`credit`, `workspace`, `knowledge`)** và **Admin Frontend (`frontend/admin-app`)** để khép kín vòng đời chuẩn bị Workspace:
1. **Worker nhận và xử lý task thực tế:** Đảm bảo Worker nhận gói tin, thực thi quy trình đồng bộ & bóc tách tài liệu, và chuyển trạng thái Workspace từ `CREATED` sang `READY` một cách tin cậy.
2. **Cơ chế báo cáo trạng thái / tiến trình (Status & Progress Reporting):** Có phương thức để Worker cập nhật tiến độ xử lý (ví dụ: đang tải tài liệu nào, đã xử lý bao nhiêu `/ tổng số` tài liệu, bước hiện tại là gì) và báo kết quả về cho hệ thống.
3. **Hiển thị tiến trình bên phía Admin (`frontend/admin-app`):** Khi Workspace vừa được tạo (`CREATED`) và đang chạy ngầm để chuyển sang `READY`, giao diện Admin cần hiển thị trực quan tiến trình xử lý để Quản trị viên nắm được trạng thái theo thời gian thực hoặc bán thời gian thực.
4. **Cơ chế xử lý lỗi luồng bất đồng bộ (Async Error Handling & Recovery):** Giải quyết bài toán khi Worker gặp lỗi (lỗi kết nối DMS, lỗi tải file, lỗi OCR/Ingestion, timeout, hoặc Redis/Worker bị ngắt giữa chừng) — bao gồm ghi nhận lỗi, chính sách thử lại (retry), trạng thái lỗi và khả năng kích hoạt chạy lại từ phía Admin.

---

## 2. Ranh giới Phân công & Nguyên tắc Phối hợp (Collaboration Boundaries)

### 2.1. Phạm vi In-Scope của Hoàng
- **Tầng Worker & Hạ tầng hàng đợi (`backend/app/workers/*`, `backend/app/infrastructure/redis.py`):**
  - Luồng `sync_dms.py`, `ingest_document.py`, `schemas.py`, `arq_worker.py` phục vụ chuẩn bị Workspace từ `CREATED` -> `READY`.
- **Tầng Backend (`credit` & `workspace`):**
  - Các API/Service phục vụ kiểm tra tiến độ, nhận tín hiệu/trạng thái từ Worker, và xử lý lỗi/retry cho Admin tại `backend/app/modules/credit/*` và `backend/app/modules/workspace/*`.
  - Mọi API dành cho Quản trị viên bắt buộc sử dụng `admin: User = Depends(require_admin)`.
- **Tầng Frontend Admin (`frontend/admin-app`):**
  - Cập nhật giao diện quản lý/chi tiết hồ sơ vay (`src/pages/applications/*`, `src/components/applications/*`, `src/services/applicationsService.ts`) để hiển thị tiến trình chuẩn bị Workspace, cảnh báo lỗi và thao tác xử lý lại (nếu có).

### 2.2. Phạm vi Out-of-Scope (Vùng cấm)
- **Tuyệt đối không can thiệp vào `frontend/user-app`** của nhánh Chuyên viên Thẩm định.
- **Không ghi đè hoặc làm hỏng** các endpoint đọc dữ liệu thẩm định của Chuyên viên (`GET /api/v1/workspaces`, `conversation`, `threads`, `bookmarks`).

---

## 3. Các Hạng mục Công việc Chi tiết

### 3.1. Xử lý Task tại Worker (`CREATED` -> `READY`)
- Rà soát và hoàn thiện luồng thực thi trong `app/workers/tasks/sync_dms.py` (và sự phối hợp với `ingest_document` / `IngestionService`):
  - Nhận `SyncDmsPayload` từ hàng đợi khi Admin nhấn tiếp nhận hồ sơ.
  - Thực hiện đồng bộ danh mục tài liệu từ DMS, tải nội dung vật lý (`store_file`), bóc tách văn bản & lập chỉ mục (`ingest`).
  - Xác định điều kiện hoàn tất (Toàn bộ tài liệu của hồ sơ đã sẵn sàng) để chuyển trạng thái `Workspace` từ `CREATED` sang `READY`.

### 3.2. Cơ chế Báo lại Tiến trình & Trạng thái từ Worker
- Xây dựng phương thức để Worker phản hồi tiến độ trong lúc đang xử lý:
  - Thông tin tiến độ cần phản ánh được: Trạng thái tổng thể của tiến trình, số lượng tài liệu đã xử lý / tổng số tài liệu, hoặc bước xử lý hiện tại.
  - Cung cấp cơ chế giao tiếp giữa Worker - Backend - Admin Frontend (ví dụ: Polling qua REST API đọc trạng thái từ DB/Redis, hoặc Server-Sent Events (SSE) / WebSocket, hoặc Redis Pub/Sub...).

### 3.3. Hiển thị Tiến trình trên Admin Portal (`frontend/admin-app`)
- Tại màn hình Danh sách hồ sơ (`ApplicationTable`) và/hoặc Chi tiết hồ sơ (`ApplicationDetailView`):
  - Thể hiện rõ trạng thái của Workspace sau khi nhấn "Tiếp nhận hồ sơ" (`CREATED` / Đang khởi tạo & xử lý tài liệu -> `READY`).
  - Hiển thị tiến trình xử lý (thanh tiến trình `ProgressBar`, bộ đếm số tài liệu `x/y`, hoặc stepper trạng thái) để Admin biết hệ thống đang làm gì.
  - Tự động cập nhật giao diện khi Workspace chuyển sang `READY` (hoặc khi xảy ra lỗi) mà không bắt buộc người dùng phải F5 toàn trang thủ công.

### 3.4. Cơ chế Xử lý Lỗi Luồng Bất đồng bộ (Error Handling & Resilience)
- **Phát hiện và phân loại lỗi:**
  - Lỗi khi đẩy job vào hàng đợi (`enqueue_job_payload` thất bại lúc ban đầu).
  - Lỗi kết nối hệ thống ngoài (DMS không phản hồi, tải file lỗi).
  - Lỗi trong quá trình bóc tách / lập chỉ mục tài liệu (`DocumentProcessingStatus.FAILED`).
  - Lỗi một phần (Partial Failure: 4/5 tài liệu thành công, 1 tài liệu lỗi) so với lỗi toàn bộ (Total Failure).
- **Xử lý & Phục hồi (Recovery):**
  - Cơ chế retry tự động ở tầng Worker hoặc xử lý giao dịch (transaction rollback / lưu trạng thái lỗi).
  - Hiển thị thông báo lỗi rõ ràng trên giao diện Admin khi quá trình chuẩn bị Workspace thất bại hoặc bị kẹt.
  - Cung cấp cơ chế cho phép Admin kích hoạt chạy lại (Retry / Re-sync) đối với các Workspace/tài liệu bị lỗi mà không cần tạo lại hồ sơ từ đầu.

---

## 4. ⚠️ LƯU Ý QUAN TRỌNG VỀ THIẾT KẾ & QUY TẮC CHO AI AGENT (BẮT BUỘC TUÂN THỦ)

> [!IMPORTANT]
> **Ghi chú dành cho Hoàng và chỉ thị bắt buộc cho AI Coding Agent:**
>
> 1. **Chưa có Best Practice cố định cho thiết kế này:**
>    Hiện tại dự án **chưa áp đặt một khuôn mẫu hay best practice cố định nào** cho việc thiết kế luồng báo cáo tiến trình và xử lý lỗi bất đồng bộ của Worker (ví dụ: chọn Polling hay SSE/WebSocket; lưu tiến độ tạm thời ở Redis hay ghi thẳng vào bảng trong Postgres; thêm trạng thái enum mới hay giữ nguyên enum hiện tại; xử lý Partial Failure như thế nào...).
> 2. **Hoàng toàn quyền lựa chọn phương án triển khai:**
>    Hoàng sẽ là người cân nhắc và tự lựa chọn hướng thiết kế phù hợp nhất với kiến trúc hiện tại và thời gian thực hiện.
> 3. **Quy tắc BẮT BUỘC đối với AI Agent (Cấm tự suy diễn):**
>    - Khi bắt đầu hỗ trợ Hoàng thực hiện task này, **Agent BẮT BUỘC phải đặt câu hỏi và đưa ra các phương án kỹ thuật để Hoàng chốt trước khi viết code.**
>    - **Tuyệt đối KHÔNG được tự ý suy diễn**, không tự ý chọn bừa một kiến trúc (như tự thêm bảng DB, tự sửa Enum trong `schema.sql`, hay tự dựng SSE/WebSocket) khi chưa có sự xác nhận rõ ràng từ Hoàng.
>    - Chỉ sau khi Hoàng đã trả lời và chốt phương án thiết kế cho từng phần (Cơ chế báo tiến trình, Cấu trúc dữ liệu lưu trạng thái/lỗi, Kịch bản retry và Giao diện hiển thị), Agent mới được phép lập kế hoạch chi tiết và tiến hành sửa code.

