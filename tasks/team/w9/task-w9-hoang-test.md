# Kế hoạch & Đặc tả Kiểm thử Tự động Tuần 9 (`pytest`) — Nhánh Quản trị viên (`dev/hoang`)

**Phân hệ phụ trách:** Quản trị Người dùng (`identity/users`), Quản lý Hồ sơ Cấp tín dụng & Vòng đời Workspace (`credit` $\leftrightarrow$ `workspace`), Luồng Bất đồng bộ ARQ Worker (`sync_dms`, `ingest_document`, `reap_stuck_ingests`) & Kho Tri Thức + Bóc tách Tài liệu (`knowledge`, `document_processing`)  
**Người thực hiện:** Nguyễn Đắc Hoàng (`dev/hoang`)  
**Căn cứ chiến lược & đặc tả:**
- [`note-local/plan/test-plan/test-strategy-and-current-status.md`](../../../note-local/plan/test-plan/test-strategy-and-current-status.md) *(Chiến lược Kiểm thử 3 Bước — Bước 2: Code Test Tự động bằng `pytest`)*
- [`tasks/team/w6/task-w6-hoang.md`](../w6/task-w6-hoang.md) *(Tuần 6: User CRUD & Tiếp nhận/Đóng Hồ sơ Tín dụng)*
- [`tasks/team/w7/task-w7-hoang.md`](../w7/task-w7-hoang.md) & [`tasks/team/w7/report-w7-hoang.md`](../w7/report-w7-hoang.md) *(Tuần 7: ARQ Worker `CREATED` $\rightarrow$ `READY`, Tiến trình Redis/SSE, Partial Failure & Retry/Reaper)*
- [`tasks/team/w8/task-w8-hoang.md`](../w8/task-w8-hoang.md) *(Tuần 8: Kho Tri Thức CRUD/Versioning/Semantic Search & Pipeline OCR/Layout/Table/Chunker/Embedder)*

---

## 1. Mục tiêu & Nguyên tắc Kiểm thử (`pytest`)

Theo **Chiến lược Kiểm thử Dự án**, chúng ta **KHÔNG** viết code test giao diện Frontend (`frontend/admin-app`) và không test những thao tác hiển thị đơn thuần, mà tập trung 100% vào **Code Test Tự động ở Backend (`backend/tests/`) bằng `pytest` + `httpx.AsyncClient` + `FakeEmbedder` / `InMemoryStorage`** cho các module do Hoàng phát triển từ Tuần 6 đến Tuần 8:

1. **Unit Tests (`backend/tests/unit/`):** Kiểm thử độc lập (không cần DB thật hay dịch vụ ngoài) cho các thuật toán xử lý tài liệu nâng cao ở Tuần 8 (`ocr.py`, `layout.py`, `table_parser.py`, `chunker.py`, `embedder.py`) và logic điều phối Worker/Retry ở Tuần 7 (`sync_dms.py`, `ingest_document.py`).
2. **Integration Tests (`backend/tests/integration/`):** Kiểm thử trực tiếp trên PostgreSQL thật (`TEST_DATABASE_URL` có `pgvector`) cho toàn bộ API và ràng buộc nghiệp vụ của 3 phân hệ Admin:
   - Quản trị người dùng (`/api/v1/users`).
   - Tiếp nhận, phân công, thử lại (Retry) và đóng hồ sơ vay (`/api/v1/credit/applications`).
   - Quản lý danh mục, tài liệu, phiên bản và tìm kiếm ngữ nghĩa Kho tri thức (`/api/v1/knowledge`).
3. **Backend API E2E Tests (`backend/tests/e2e/`):** Kiểm thử luồng nối thông liên phân hệ từ đầu đến cuối qua HTTP API: **Admin đồng bộ/tiếp nhận hồ sơ & phân công chuyên viên $\rightarrow$ Worker bóc tách tài liệu chuyển Workspace sang `READY` $\rightarrow$ Chuyên viên truy cập thẩm định $\rightarrow$ Admin đóng hồ sơ (`CLOSED`) $\rightarrow$ Chuyên viên lập tức bị thu hồi quyền truy cập (`403 Forbidden`)**.

---

## 2. Ranh giới Phân công Kiểm thử (Scope & Boundaries)

### 2.1. Phạm vi của Hoàng (In-Scope)
- **Các module Backend cần được kiểm thử:**
  - `backend/app/modules/identity/` *(Phần Admin User CRUD: `users_controller.py`, `users_service.py`, `dtos/users.py`)*.
  - `backend/app/modules/credit/` *(Toàn bộ `credit_controller.py`, `credit_service.py`, `credit_repository.py`)*.
  - `backend/app/modules/workspace/` *(Phần điều phối vòng đời từ Admin/Worker: `create_workspace_for_application`, `close_workspace_by_application`, `retry_workspace_processing`, `get_workspace_document_counts`)*.
  - `backend/app/workers/` *(Toàn bộ `sync_dms.py`, `ingest_document.py`, `sync_los.py`, `schemas.py`, `arq_worker.py`)*.
  - `backend/app/infrastructure/document_processing/` *(Toàn bộ `ocr.py`, `layout.py`, `table_parser.py`, `chunker.py`, `embedder.py`)*.
  - `backend/app/modules/knowledge/` *(Toàn bộ `knowledge_controller.py`, `knowledge_service.py`, `knowledge_repository.py`, `content_service.py`, `ingestion_service.py`)*.
- **Các file Test Hoàng phụ trách tạo mới / mở rộng:**
  1. `backend/tests/unit/test_document_processing.py` *(Mở rộng thêm test cho các tính năng nâng cấp Tuần 8)*.
  2. `backend/tests/unit/test_worker_schemas.py` *(Mở rộng thêm unit test cho logic Worker Tuần 7: `_refresh_workspace_readiness`, Partial/Total failure, Retry & Reaper)*.
  3. `backend/tests/integration/test_admin_users_and_credit.py` *(Tạo mới — Integration test cho User CRUD & Credit Application Lifecycle)*.
  4. `backend/tests/integration/test_knowledge_and_ingestion.py` *(Tạo mới hoặc mở rộng từ `test_ingestion_and_search.py` — Integration test cho Knowledge Categories, Documents, Versions, Retry-Ingest & Active Semantic Search)*.
  5. `backend/tests/e2e/test_admin_credit_workspace_flow.py` *(Tạo mới — E2E test cho luồng vòng đời hồ sơ Admin $\leftrightarrow$ Worker $\leftrightarrow$ Analyst)*.

### 2.2. Ngoài phạm vi của Hoàng (Out-of-Scope — Phần của Ngân)
- Không sửa hoặc viết đè vào các file test của nhánh Chuyên viên: `test_agent_loop_phase1.py`, `test_investigation_step0.py`, `test_conversation.py`, `test_w9_analyst_features.py`.
- Không viết code test cho giao diện React (`frontend/admin-app`, `frontend/user-app`).

---

## 3. Đặc tả Chi tiết Các Hạng mục Test Cần Viết

### 3.1. Nhóm 1 — Unit Tests: Pipeline Xử lý Tài liệu & Bóc tách Bảng (Tuần 8)
- **File mục tiêu:** `backend/tests/unit/test_document_processing.py`
- **Các kịch bản (Test Cases) bắt buộc bổ sung:**
  1. **Bộ lọc nhiễu Chữ ký số CA & Con dấu đỏ tiếng Việt (`ocr.py`):**
     - `test_ca_signature_and_seal_filtering()`: Kiểm chứng `_is_ca_signature_text`, `_is_companion_seal_box`, `_is_narrow_seal_block` và `_clean_ocr_text` nhận diện và loại bỏ chính xác các chuỗi chữ ký điện tử (`"Digitally signed by"`, `"Ký bởi: CÔNG TY..."`, `"OID.0.9.2342"`, ký tự CJK nhiễu) nhưng giữ nguyên văn bản báo cáo tài chính hợp lệ.
     - `test_cooperative_cancellation_stops_extraction()`: Khi `cancel_event.set()` được bật trước/trong khi đọc trang PDF, engine ném đúng `OcrCancelledError` ngay lập tức.
  2. **Chuẩn hóa Hệ tọa độ & Gom đoạn văn Pháp lý Tiếng Việt (`layout.py`):**
     - `test_scale_box_and_bbox_norm()`: Kiểm chứng quy đổi tọa độ pixel sang hệ Point (1/72 inch) và tọa độ chuẩn hóa `bbox_norm = [x0/w, y0/h, x1/w, y1/h]` luôn nằm trong đoạn `[0.0, 1.0]`.
     - `test_group_lines_splits_on_vietnamese_legal_headings()`: Các dòng bắt đầu bằng `"Điều 1."`, `"Khoản 2."`, `"Mục I."`, `"Chương II"`, `"a)"` phải được ngắt thành các đoạn văn (`paragraph`) độc lập, không bị gộp dính vào đoạn trước.
  3. **Trích xuất Cấu trúc Bảng & Xuất Markdown (`table_parser.py`):**
     - `test_detect_tables_from_lines_and_to_markdown()`: Truyền danh sách các dòng có tọa độ $(X, Y)$ xếp thành lưới $\ge 3$ hàng $\times$ $\ge 2$ cột $\rightarrow$ nhận diện đúng `TableData` và xuất chuỗi Markdown Table (`| ... | ... |` kèm dòng phân cách `| --- | --- |`).
     - `test_extract_pdf_tables_removes_empty_phantom_columns()`: Tạo bảng trên trang PyMuPDF có cột rỗng ảo $\rightarrow$ kiểm chứng kết quả đã lọc bỏ cột rỗng.
  4. **Chunking Bảng dài lặp lại Header & Bảo toàn Âm tiết Tiếng Việt (`chunker.py`):**
     - `test_chunk_table_repeats_header_when_split()`: Khi một block có `block_type="table"` dài vượt `max_chars` (ví dụ 2500 ký tự > 1200) và bị tách thành nhiều chunk, **mọi chunk con sinh ra đều phải giữ lại dòng Header tiêu đề cột ở đầu bảng**.
     - `test_chunker_never_splits_mid_vietnamese_word()`: Khi cắt đoạn văn tiếng Việt có dấu dài vượt `max_chars`, điểm cắt luôn rơi vào khoảng trắng gần nhất, không cắt đôi từ (ví dụ không cắt chữ `"doanh"` thành `"doa"` và `"nh"`).
  5. **Embedding Matryoshka Truncation & L2 Normalization (`embedder.py`):**
     - `test_truncate_and_normalize_vector_to_1024_dim()`: Giả lập vector đầu ra 1536 hoặc 2048 chiều $\rightarrow$ qua `_truncate_and_normalize(..., dim=1024)` phải trả về đúng `1024` chiều và có chuẩn độ dài L2 $\approx 1.0$ ($\sum v_i^2 \approx 1.0$).

---

### 3.2. Nhóm 2 — Unit Tests: Điều phối ARQ Worker, Partial Failure & Retry/Reaper (Tuần 7)
- **File mục tiêu:** `backend/tests/unit/test_worker_schemas.py` *(hoặc tách thêm `backend/tests/unit/test_worker_tasks.py`)*
- **Các kịch bản (Test Cases) bắt buộc bổ sung:**
  1. **Quyết định trạng thái Workspace sau khi Ingest (`_refresh_workspace_readiness` trong `ingest_document.py`):**
     - **Kịch bản Đang xử lý (`pending > 0`):** Có 3 tài liệu (`1 INDEXED`, `0 FAILED`, `2 PENDING`) $\rightarrow$ Workspace giữ nguyên `CREATED`, phát sự kiện Redis `workspace_progress`.
     - **Kịch bản Hoàn tất 100% (`pending == 0, indexed == 3, failed == 0`):** Workspace chuyển sang `READY`, phát sự kiện `workspace_ready` với `has_failures = False`.
     - **Kịch bản Lỗi một phần — Fail-Soft (`pending == 0, indexed == 2, failed == 1`):** Workspace **vẫn chuyển sang `READY`** để không chặn chuyên viên làm việc, nhưng phát sự kiện `workspace_ready` kèm `has_failures = True` và cảnh báo số tệp lỗi.
     - **Kịch bản Lỗi toàn bộ — Total Failure (`pending == 0, indexed == 0, failed == 3`):** Workspace **giữ nguyên ở `CREATED`** (không lên `READY`), phát sự kiện `workspace_failed`.
  2. **Phân loại lỗi Tạm thời (Auto-Retry) vs. Lỗi Vĩnh viễn trong `ingest_document`:**
     - Khi gặp lỗi tạm thời (`OcrEngineUnavailableError` hoặc lỗi mạng/timeout) ở `job_try = 1 < MAX_TRIES (3)` $\rightarrow$ Worker ném `arq.Retry(defer=30)` để tự động thử lại.
     - Khi gặp lỗi vĩnh viễn (`UnsupportedDocumentError` hoặc `NotFoundError`) $\rightarrow$ Worker đánh dấu `DocumentContent.status = FAILED` ngay lập tức, lưu lỗi vào Redis `credit:doc_error:{cid}` và **không** ném `Retry`.
  3. **Cron Reaper dọn dẹp tài liệu bị kẹt (`reap_stuck_ingests`):**
     - Khi một `DocumentContent` ở trạng thái `PENDING` / `TEXT_EXTRACTED` quá 180 giây và đã mất heartbeat Redis (`credit:ingest_hb:{cid}`) $\rightarrow$ Reaper tự động chuyển trạng thái sang `FAILED`, ghi thông báo lỗi gián đoạn và gọi `_refresh_workspace_readiness`.

---

### 3.3. Nhóm 3 — Integration Tests: Quản trị Người dùng & Vòng đời Hồ sơ Tín dụng (Tuần 6 & Tuần 7)
- **File mục tiêu:** `backend/tests/integration/test_admin_users_and_credit.py` *(Tạo mới)*
- **Các kịch bản (Test Cases) bắt buộc triển khai trên PostgreSQL thật:**
  1. **Phân quyền & CRUD Người dùng (`/api/v1/users`):**
     - **Chốt chặn phân quyền (`require_admin`):** Tài khoản `ANALYST` gọi bất kỳ API nào trong `GET/POST/PUT/DELETE /api/v1/users` đều bị chặn với `403 Forbidden`.
     - **Tạo tài khoản & Chống trùng lặp:** Admin tạo user mới (`201 Created`), mật khẩu được băm `bcrypt` (không lưu plain-text); tạo trùng `username` hoặc `email` bị chặn với `409 Conflict`.
     - **Tìm kiếm, Lọc & Cập nhật (`is_active`, `role`):** Lọc danh sách theo `role=ANALYST`, `is_active=True`, tìm kiếm theo từ khóa; cập nhật khóa tài khoản (`is_active=False`) và đặt lại mật khẩu (`POST /api/v1/users/{id}/reset-password`) hoạt động chính xác.
  2. **Quản lý & Tiếp nhận Hồ sơ Cấp tín dụng (`/api/v1/credit/applications`):**
     - **Danh sách & Chi tiết hồ sơ:** `GET /api/v1/credit/applications` hỗ trợ phân trang, lọc theo `status`, tìm theo tên công ty / mã số thuế; `GET /api/v1/credit/applications/{id}` trả về đầy đủ thông tin công ty, khoản vay và danh sách tài liệu kèm tiến độ (`total_documents`, `indexed_documents`, `failed_documents`, `pending_documents`).
     - **Tiếp nhận hồ sơ (`POST /api/v1/credit/applications/{id}/process`):**
       - Chuyển trạng thái `CreditApplication.status` từ `RECEIVED` sang `IN_PROCESSING`.
       - Tự động khởi tạo `Workspace` (`status = CREATED`), tạo bản ghi phân công `WorkspaceAssignment` (`status = ASSIGNED`) cho đúng `analyst_id`, liên kết các `SourceDocument` vào `workspace_id`, và đẩy job `SyncDmsPayload` vào hàng đợi (mock `enqueue_job_payload`).
       - Kiểm tra ràng buộc: Nếu phân công cho một `user_id` không tồn tại hoặc không có vai trò `ANALYST` (ví dụ gán nhầm cho `ADMIN` hoặc user đã bị khóa), API phải từ chối với `400/404/422`.
  3. **Cơ chế Thử lại / Phục hồi từ phía Admin (`POST /api/v1/credit/applications/{id}/retry`):**
     - **Chế độ 1 (Retry 1 tài liệu lỗi cụ thể `doc_id`):** Khi 1 tài liệu có `DocumentContent.status = FAILED`, gọi `/retry` với `{"doc_id": "..."}` $\rightarrow$ đặt lại `DocumentContent.status = PENDING`, xóa lỗi Redis và đẩy job `IngestDocumentPayload(content_id=..., force=True)`.
     - **Chế độ 2 (Retry toàn bộ hồ sơ `doc_id = null`):** Đặt lại toàn bộ các tài liệu `FAILED` của hồ sơ về `PENDING` và đẩy `SyncDmsPayload(workspace_id=..., force=True)`.
  4. **Đóng hồ sơ tín dụng (`POST /api/v1/credit/applications/{id}/close`):**
     - Chuyển trạng thái `CreditApplication.status` sang `CLOSED` và đồng thời cập nhật `Workspace.status` sang `CLOSED`.

---

### 3.4. Nhóm 4 — Integration Tests: Phân hệ Kho Tri Thức & Versioning (Tuần 8)
- **File mục tiêu:** `backend/tests/integration/test_knowledge_and_ingestion.py` *(Tạo mới hoặc mở rộng `test_ingestion_and_search.py`)*
- **Các kịch bản (Test Cases) bắt buộc triển khai trên PostgreSQL thật (`pgvector`):**
  1. **Quản lý Danh mục Kho tri thức (`/api/v1/knowledge/categories`):**
     - Tạo danh mục mới (`201 Created`), kiểm tra chặn trùng tên không phân biệt hoa thường (`"Quy định Tín dụng"` vs `"quy định tín dụng"` $\rightarrow$ `409 Conflict`).
     - Hiển thị đúng số lượng tài liệu `document_count` trong từng danh mục.
     - **Ràng buộc chống xóa danh mục đang chứa tài liệu:** Khi danh mục đang có $\ge 1$ tài liệu, gọi `DELETE /api/v1/knowledge/categories/{id}` phải bị chặn với `409 Conflict`. Chỉ khi xóa hoặc chuyển hết tài liệu sang danh mục khác mới cho phép xóa danh mục (`204 No Content`).
  2. **Upload Tài liệu, Khử trùng SHA-256 & Ràng buộc Ngày hiệu lực (`/api/v1/knowledge/documents`):**
     - Upload tài liệu multipart (`POST /api/v1/knowledge/documents`) tạo đồng thời `DocumentContent` + `KnowledgeDocument` + `KnowledgeDocumentVersion (version_number = 1)`.
     - Kiểm tra ràng buộc `expiry_date < effective_date` bị chặn với `400/422`.
     - Kiểm tra file vượt quá dung lượng tối đa (`> 25 MB`) hoặc MIME type không hỗ trợ bị chặn đúng quy định.
     - Upload 2 văn bản có cùng nội dung byte $\rightarrow$ `ContentService.store_file` tái sử dụng cùng một `content_id` theo mã băm `SHA-256`.
  3. **Quản lý Đa Phiên bản (`v1`, `v2`, ...) & Retry Ingest (`/api/v1/knowledge/versions`):**
     - Upload phiên bản mới (`POST /api/v1/knowledge/documents/{doc_id}/versions`) $\rightarrow$ tự động tăng `version_number = 2`.
     - Truy vấn danh sách tài liệu (`GET /api/v1/knowledge/documents`) luôn hiển thị thông tin của **phiên bản mới nhất (`v2`)** và `version_count = 2`.
     - **Chặn xóa phiên bản duy nhất:** Nếu tài liệu chỉ có 1 phiên bản (`v1`), gọi `DELETE /api/v1/knowledge/versions/{version_id}` phải ném `409 Conflict` (hướng dẫn xóa cả tài liệu). Nếu có 2 phiên bản (`v1`, `v2`), xóa `v1` thành công.
     - **Retry Ingest phiên bản lỗi:** Khi một phiên bản có `DocumentContent.status = FAILED`, gọi `POST /api/v1/knowledge/versions/{version_id}/retry-ingest` $\rightarrow$ chuyển trạng thái về `PENDING` và gọi `enqueue_ingest(force=True)`.
  4. **Tìm kiếm Ngữ nghĩa Chỉ lấy Phiên bản Mới nhất & Đang Hiệu lực (`GET /api/v1/knowledge/search`):**
     - Tạo tài liệu có `v1` (nội dung cũ: *"Trần LTV tối đa là 80%"*) và `v2` (nội dung mới đã `INDEXED`: *"Trần LTV tối đa giảm xuống 70%"*), cùng 1 tài liệu khác đã hết hạn (`expiry_date < today`).
     - Khi gọi `GET /api/v1/knowledge/search?q=Trần LTV&active_only=true`: Kết quả trả về **chỉ chứa chunk của `v2` đang hiệu lực**, tuyệt đối không trả về chunk của `v1` cũ hay tài liệu đã hết hạn (`expiry_date`).

---

### 3.5. Nhóm 5 — Backend API E2E Test: Vòng đời Hồ sơ Xuyên Phân hệ (Admin $\leftrightarrow$ Worker $\leftrightarrow$ Analyst)
- **File mục tiêu:** `backend/tests/e2e/test_admin_credit_workspace_flow.py` *(Tạo mới — hoặc phối hợp viết kịch bản 2 trong `backend/tests/e2e/test_qa_flow.py`)*
- **Kịch bản E2E hoàn chỉnh (`test_e2e_credit_application_to_workspace_lifecycle`):**
  1. **Bước 1 (Admin đồng bộ & tiếp nhận hồ sơ):**
     - Admin đăng nhập (`POST /api/v1/auth/login`), kích hoạt đồng bộ hồ sơ từ LOS (`POST /api/v1/credit/applications/sync-los`) hoặc lấy hồ sơ đang ở trạng thái `RECEIVED`.
     - Admin gọi `POST /api/v1/credit/applications/{app_id}/process` phân công cho Chuyên viên `analyst_1`.
     - Kiểm chứng API trả về `status = IN_PROCESSING`, `workspace_status = CREATED`.
  2. **Bước 2 (Worker đồng bộ DMS & bóc tách tài liệu chuyển Workspace sang `READY`):**
     - Chạy hàm worker `sync_dms` và `ingest_document` (với `InMemoryStorage` + `FakeEmbedder`) cho `workspace_id` vừa tạo.
     - Kiểm chứng toàn bộ `SourceDocument` đã gắn `content_id`, sinh `DocumentChunk` trong DB, và `Workspace.status` tự động chuyển từ `CREATED` sang `READY`.
     - Admin gọi lại `GET /api/v1/credit/applications/{app_id}` thấy `workspace_status == "READY"` và `indexed_documents == total_documents > 0`.
  3. **Bước 3 (Chuyên viên được phân công truy cập Workspace):**
     - `analyst_1` đăng nhập, gọi `GET /api/v1/workspaces` $\rightarrow$ thấy đúng Workspace vừa `READY`.
     - `analyst_2` (không được phân công) gọi `GET /api/v1/workspaces/{ws_id}` $\rightarrow$ bị chặn `403 Forbidden`.
  4. **Bước 4 (Admin đóng hồ sơ $\rightarrow$ Khóa ngay quyền truy cập của Chuyên viên):**
     - Admin gọi `POST /api/v1/credit/applications/{app_id}/close`.
     - Kiểm chứng cả `CreditApplication.status` và `Workspace.status` đều chuyển sang `CLOSED`.
     - Ngay lập tức, `analyst_1` gọi lại `GET /api/v1/workspaces/{ws_id}` hoặc gửi câu hỏi vào Workspace đó $\rightarrow$ bị từ chối với **`403 Forbidden`** (đảm bảo chuẩn bảo mật `NFR-002`).

---

## 4. Hướng dẫn Chạy Test & Tiêu chí Nghiệm thu (Acceptance Criteria)

1. **Lệnh chạy kiểm thử tại thư mục `backend/`:**
   ```bash
   # 1. Kiểm tra chất lượng mã nguồn & linter
   ruff check app tests

   # 2. Chạy toàn bộ Unit Tests (không cần DB)
   pytest tests/unit -v

   # 3. Chạy Integration Tests & E2E Tests (yêu cầu PostgreSQL có pgvector đang chạy)
   pytest tests/integration tests/e2e -v
   ```
2. **Tiêu chí hoàn thành (Definition of Done):**
   - Toàn bộ các bài test trong 5 nhóm trên (`unit`, `integration`, `e2e`) chạy **PASS 100% (`0 failed`, `0 errors`)**.
   - Không sử dụng bất kỳ cơ chế bypass xác thực nào trong code chính thức; mọi test gọi API Admin đều đăng nhập lấy JWT token thật của `ADMIN` và kiểm chứng cả trường hợp `ANALYST` gọi vào bị chặn `403`.
   - `ruff check app tests` sạch lỗi (`All checks passed!`).
   - Kiểm tra `git status` trước khi commit: không có file rác và không chạm vào các file thuộc phạm vi của nhánh `dev/ngan`.
