# Kế hoạch & Đặc tả Công việc Tuần 9 (Week 9 Task Specification)
**Phân hệ:** Hoàn thiện Toàn diện Cổng Chuyên viên Thẩm định (`CreditAnalystUI` — `frontend/user-app`) & Các API Nghiệp vụ Chuyên viên (`UC-05a`, `UC-05b`, `UC-07`, `UC-08`, `UC-09`, `UC-10`) — Nhánh `dev/ngan`  
**Căn cứ kiến trúc & đặc tả:**
- [`docs/system_design_architecture_context.md`](../../../docs/system_design_architecture_context.md)
- [`docs/schema.sql`](../../../docs/schema.sql)
- [`docs/external-system-research.md`](../../../docs/external-system-research.md)
- [`tasks/team/w6/task-w6-ngan.md`](../w6/task-w6-ngan.md), [`tasks/team/w7/task-w7-ngan.md`](../w7/task-w7-ngan.md), [`tasks/team/w8/task-w8-ngan.md`](../w8/task-w8-ngan.md)

**Mục tiêu trọng tâm Tuần 9:** Sau khi đã hoàn thiện luồng Xác thực & Khung hội thoại (Tuần 6), Điều phối Intent Gate & Streaming SSE (Tuần 7), và Vòng lặp ReAct Agent 다 bước với 5 công cụ điều tra lưu vết vào PostgreSQL (Tuần 8), Tuần 9 tập trung **khép kín 100% các Use Case phía Chuyên viên Thẩm định (`ANALYST`) trên cả Backend và Giao diện `frontend/user-app`**:
1. **UC-07 (View Evidence Citations):** Hiển thị danh sách Bằng chứng (`Evidence`) & Trích dẫn (`Citation`) đa hình ngay trên từng câu trả lời của AI; bấm vào mã trích dẫn để mở **Trình xem Tài liệu gốc & Highlight đoạn trích (`DocumentChunk`)** hoặc **Trình xem Bản ghi Kiểm toán CIC/T24 (`ExternalQueryRecord`)**.
2. **UC-08 (Manage Saved Q&A / Bookmarks):** Lưu dấu trang (Bookmark) kèm ghi chú cho từng lượt hỏi đáp ngay trong luồng chat, chỉnh sửa ghi chú, xóa bookmark, tìm kiếm và bấm nhảy trực tiếp từ Tab Đánh dấu tới đúng lượt hội thoại gốc.
3. **UC-09 (Submit Answer Feedback):** Đánh giá chất lượng câu trả lời (`GOOD` / `BAD`), bắt buộc chọn ít nhất 1 trong 10 mã lỗi chuẩn hóa (`FeedbackReason`) kèm nhận xét khi chọn `BAD`, và đồng bộ điểm đánh giá (`score`) trực tiếp lên Langfuse Trace.
4. **UC-05b (Search & Inspect Documents in DMS / Knowledge Base):** Tìm kiếm tài liệu theo từ khóa/ngữ nghĩa và duyệt danh mục tài liệu hồ sơ vay (`SourceDocument`) + quy định nội bộ ngay trên giao diện Workspace.
5. **UC-05a (Query Direct Credit Information — CIC & T24):** Giao diện tra cứu trực tiếp dữ liệu CIC (theo MST) và Core Banking T24 (theo mã CIF & khoảng thời gian), kiểm tra quyền Workspace, gắn cờ cảnh báo nếu định danh CIC không khớp MST hồ sơ, và bắt buộc ghi nhật ký kiểm toán bất biến (`ExternalQueryRecord` với `user_id`).
6. **UC-10 (Manage Workspaces and Conversations):** Đổi tên luồng hội thoại (`ConversationThread`), xóa luồng hội thoại, tìm kiếm nhanh hội thoại và đồng bộ hiển thị tiến trình suy luận đa bước ReAct trên giao diện chat.

---

## 1. Phạm vi Công việc & Ranh giới Tuần 9 (Scope & Boundaries)

### 1.1. Đối chiếu Trạng thái Hiện tại & Khoảng trống Cần Hoàn thiện (Gap Analysis)

| Use Case theo Đặc tả (`docs/`) | Trạng thái sau Tuần 6–8 | Hạng mục cần hoàn thiện trong Tuần 9 (`dev/ngan`) |
| :--- | :--- | :--- |
| **UC-06** *(Request Issue Verification)* | Backend ReAct Agent Loop 5 tools đã hoàn chỉnh (W8). Tuy nhiên UI `TurnMessageList.tsx` và `ThreadHeader.tsx` vẫn còn nhãn `"Điều tra AI (Bước 0)"` / `"Mô phỏng"`. | Cập nhật `TurnMessageList.tsx`, `conversation.store.ts`, `ThreadHeader.tsx` để hiển thị tiến trình gọi 5 công cụ đa bước thời gian thực (`phase="tool_execution"`, `force_final_synthesis`) và số bước suy luận thực tế. |
| **UC-07** *(View Evidence Citations)* | Backend đã lưu chuỗi `Evidence` $\rightarrow$ `Citation` $\rightarrow$ `CitationReference` (`chunk_id` XOR `record_id`) vào DB, nhưng `TurnOut` chưa trả kèm danh sách này ra API và UI chưa hiển thị. | Mở rộng DTO `TurnOut` trả kèm danh sách `evidences` (đã làm giàu metadata tài liệu/bản ghi ngoài); xây dựng API đọc chi tiết chunk/tài liệu & bản ghi ngoài; dựng **Drawer Trình xem Trích dẫn & Highlight (`CitationInspectorDrawer`)** trên `user-app`. |
| **UC-08** *(Manage Saved Q&A / Bookmarks)* | Mới chỉ có `GET /workspaces/{id}/bookmarks` và Tab danh sách tĩnh ở `workspace.tsx`. Chưa có API/UI tạo, sửa ghi chú, xóa bookmark trên từng Turn. | Xây dựng API `PUT` (tạo/cập nhật ghi chú) & `DELETE` bookmark cho Turn; thêm nút Bookmark + `BookmarkModal` trên từng câu trả lời AI; hỗ trợ tìm kiếm, sửa/xóa và bấm từ Tab Đánh dấu nhảy thẳng tới Turn trong Thread. |
| **UC-09** *(Submit Answer Feedback)* | Đã có model `Feedback` và DTO `FeedbackCreate`/`FeedbackOut`, nhưng chưa có API Controller/Service và chưa có nút đánh giá trên UI. | Xây dựng API `PUT` / `DELETE` feedback cho Turn (kiểm tra ràng buộc `rating == BAD` bắt buộc có `reasons`, đẩy score lên Langfuse); thêm cụm nút `ThumbsUp` / `ThumbsDown` và `FeedbackModal` với 10 mã lỗi chuẩn hóa. |
| **UC-05b** *(Search Documents in DMS)* | Backend đã có `SearchDocumentsTool` và `ListDocumentsTool` cho Agent, nhưng chưa mở REST API tra cứu tài liệu cấp Workspace cho Chuyên viên trên UI. | Mở API liệt kê & tìm kiếm tài liệu trong phạm vi Workspace (`GET /workspaces/{id}/documents`, `/documents/search`, `/documents/{content_id}/chunks`, `/documents/{content_id}/file`); xây dựng Tab **Tài liệu & Tra cứu DMS** trên `workspace.tsx`. |
| **UC-05a** *(Query Direct Credit Info CIC/T24)* | `external_query_controller.py` đang để trống (`# TODO(ban): UC-05`). Chuyên viên chưa có màn hình tra cứu trực tiếp CIC/T24. | Hoàn thiện `external_query_controller.py` & `external_query_service.py` (`POST /cic`, `POST /t24`, `GET /history` kèm cờ cảnh báo lệch MST và ghi `ExternalQueryRecord`); xây dựng Tab **Tra cứu Trực tiếp CIC / T24** trên `workspace.tsx`. |
| **UC-10** *(Manage Conversations)* | Đã có tạo Thread và xem danh sách Thread. Chưa có đổi tên Thread, xóa Thread và tìm kiếm Thread. | Bổ sung API `PATCH` (đổi tên) và `DELETE` (xóa) Thread; cập nhật `ThreadHeader.tsx`, `WorkspaceSidebar.tsx` và `workspace.tsx` hỗ trợ đổi tên, xóa và lọc tìm kiếm cuộc trò chuyện. |

### 1.2. Ranh giới Phân hệ (`AGENTS.md` Compliance)
- **In-Scope (Phạm vi được phép chỉnh sửa):**
  - Toàn bộ ứng dụng cổng Chuyên viên: `frontend/user-app/src/**`.
  - Các file kiểu dữ liệu dùng chung cho Chuyên viên: `frontend/shared-types/{conversation,workspace,investigation,external_query,index}.ts`.
  - Các module Backend thuộc phân hệ Chuyên viên:
    - `backend/app/modules/conversation/**` (Threads, Turns, Bookmarks, Feedbacks).
    - `backend/app/modules/investigation/**` (Truy vấn Evidence/Citation làm giàu cho Turn & Run).
    - `backend/app/modules/external_query/**` (API tra cứu trực tiếp CIC/T24 có ghi audit log `user_id`).
    - `backend/app/modules/workspace/**` (Các endpoint **Read-only** phục vụ Chuyên viên tra cứu danh sách tài liệu, tìm kiếm chunk và xem file trong Workspace được phân công với `Depends(require_workspace_access)`).
- **Out-of-Scope (Vùng cấm tuyệt đối):**
  - Không can thiệp vào `frontend/admin-app/**`.
  - Không chỉnh sửa logic nghiệp vụ của Admin trong `backend/app/modules/credit/**`, `backend/app/modules/identity/users_*`, `backend/app/modules/audit/**`, hoặc pipeline worker OCR/Ingestion trong `backend/app/infrastructure/document_processing/**`.
  - Tuyệt đối không bypass xác thực; mọi API cấp Workspace của Chuyên viên phải dùng `ws: Workspace = Depends(require_workspace_access)` và `user: User = Depends(get_current_user)`.

---

## 2. Kiến trúc Luồng Nghiệp vụ & Sơ đồ Tương tác (Architecture & Flows)

### 2.1. Sơ đồ Tổng thể Không gian Làm việc của Chuyên viên (`CreditAnalystUI` — Tuần 9)

```mermaid
flowchart TD
    Analyst["Chuyên viên Thẩm định (ANALYST)"] --> WsOverview["Màn hình Workspace Overview<br/>(/workspaces/:workspaceId)"]
    Analyst --> ThreadView["Màn hình Hội thoại Điều tra<br/>(/workspaces/:workspaceId/threads/:threadId)"]

    subgraph WorkspacePortal ["4 Không gian Công cụ trên Workspace Overview"]
        WsOverview --> TabThreads["Tab 1: Cuộc trò chuyện (UC-10)<br/>Tìm kiếm, Đổi tên, Xóa, Mở Thread"]
        WsOverview --> TabBookmarks["Tab 2: Đánh dấu - Saved Q&A (UC-08)<br/>Lọc ghi chú, Sửa/Xóa, Nhảy tới đúng Turn"]
        WsOverview --> TabDocs["Tab 3: Tài liệu Hồ sơ & Tìm kiếm DMS (UC-05b)<br/>Danh mục tài liệu, Tìm kiếm từ khóa/Vector, Xem trang gốc"]
        WsOverview --> TabExt["Tab 4: Tra cứu Trực tiếp CIC & T24 (UC-05a)<br/>Tra cứu MST/CIF, Cảnh báo lệch MST, Ghi Audit Log"]
    end

    subgraph ConversationView ["Tương tác trên Từng Lượt Hỏi Đáp (InteractionTurn)"]
        ThreadView --> TurnBubble["Bong bóng Phản hồi AI<br/>(Markdown + Bảng số liệu + Tiến trình ReAct Đa bước)"]
        TurnBubble --> CitCards["Thẻ Bằng chứng & Mã Trích dẫn (UC-07)<br/>([1] Tài liệu DMS/KB | [2] Báo cáo CIC/T24)"]
        TurnBubble --> BmAction["Nút Đánh dấu & Ghi chú (UC-08)<br/>(BookmarkModal -> PUT/DELETE /bookmark)"]
        TurnBubble --> FbAction["Nút Đánh giá GOOD / BAD (UC-09)<br/>(FeedbackModal 10 mã lỗi -> PUT /feedback + Langfuse Score)"]
    end

    CitCards --> InspectorDrawer["Drawer Trình xem Bằng chứng & Trích dẫn (CitationInspectorDrawer)"]
    TabDocs --> InspectorDrawer
    TabExt --> InspectorDrawer

    InspectorDrawer --> DocViewer["Chế độ Xem Tài liệu (DocumentChunk):<br/>- Hiển thị PDF / Trang trích xuất OCR<br/>- Tự động nhảy tới page_number<br/>- Highlight đoạn văn bản & Bounding Box"]
    InspectorDrawer --> ExtViewer["Chế độ Xem Bản ghi Hệ thống Ngoài (ExternalQueryRecord):<br/>- Thông tin kiểm toán (Mã hệ thống, Lookup Key, Thời điểm)<br/>- Bảng chi tiết Dư nợ CIC / Sao kê & Doanh số T24<br/>- Raw JSON Payload bất biến"]
```

---

## 3. Đặc tả Chi tiết Các Hạng mục Backend (`backend/app/modules`)

### 3.1. Làm giàu Dữ liệu Bằng chứng, Trích dẫn Đa hình, Bookmark & Feedback trên `TurnOut` (UC-07, UC-08, UC-09)
- **Files:**
  - `backend/app/modules/conversation/dtos/conversation.py`
  - `backend/app/modules/investigation/dtos/investigation.py`
  - `backend/app/modules/investigation/repositories/investigation_repository.py`
  - `backend/app/modules/conversation/services/conversation_service.py`
- **Đặc tả kỹ thuật:**
  1. **Mở rộng DTO Trích dẫn làm giàu (`EnrichedCitationOut` & `EnrichedEvidenceOut`):**
     - Khi trả về một `InteractionTurn` có `investigation_run_id != NULL`, nạp kèm danh sách `evidences` thuộc `run_id` đó.
     - Với mỗi `CitationReference` (tuân thủ ràng buộc XOR `document_chunk_id` hoặc `external_query_record_id`):
       - **Trường hợp 1 — Trích dẫn Tài liệu (`source_type = "DOCUMENT_CHUNK"`):**
         - Join `DocumentChunk` $\rightarrow$ `DocumentContent` và đối chiếu với `SourceDocument` (trong Workspace) hoặc `KnowledgeDocumentVersion` (trong Kho tri thức) để trả về đầy đủ:
           - `chunk_id`, `content_id`, `doc_id`, `doc_title`, `document_type`, `source_scope` (`"WORKSPACE"` hoặc `"KNOWLEDGE"`), `page_number`, `paragraph_index`, `bounding_boxes`, `chunk_text`, `quote_snippet`.
       - **Trường hợp 2 — Trích dẫn Hệ thống Ngoài (`source_type = "EXTERNAL_RECORD"`):**
         - Join `ExternalQueryRecord` $\rightarrow$ `ExternalSourceSystem` để trả về:
           - `external_query_record_id` (`record_id`), `system_code` (`"CIC"` | `"T24"`), `system_name`, `lookup_key`, `queried_at`, `start_date`, `end_date`, `response_status`, `quote_snippet`.
  2. **Đính kèm Trạng thái Bookmark & Feedback của Chuyên viên hiện tại trên `TurnOut`:**
     - Mở rộng `TurnOut` thêm các trường:
       - `evidences: list[EnrichedEvidenceOut] = []`
       - `run_status: RunStatus | None = None`
       - `termination_reason: TerminationReason | None = None`
       - `iteration_steps: int | None = None`
       - `bookmark: BookmarkOut | None = None` (dấu trang của `current_user` trên turn này, nếu có)
       - `feedback: FeedbackOut | None = None` (đánh giá của `current_user` trên turn này, nếu có)
     - Đảm bảo cả API `GET /api/v1/workspaces/{workspace_id}/threads/{thread_id}` lẫn sự kiện SSE `final` của `/turns/stream` đều trả về `TurnOut` đã được nạp đầy đủ `evidences` để giao diện hiển thị ngay lập tức sau khi stream xong mà không cần F5.

### 3.2. API Quản lý Bookmark (UC-08) & Đánh giá Feedback kèm Langfuse Scoring (UC-09)
- **Files:**
  - `backend/app/modules/conversation/controllers/conversation_controller.py`
  - `backend/app/modules/conversation/services/conversation_service.py`
  - `backend/app/modules/conversation/repositories/conversation_repository.py`
  - `backend/app/modules/conversation/dtos/conversation.py`
- **Danh sách API & Logic nghiệp vụ:**
  1. **`PUT /api/v1/workspaces/{workspace_id}/threads/{thread_id}/turns/{turn_id}/bookmark` (`response_model=BookmarkOut`):**
     - Kiểm tra quyền truy cập Workspace (`Depends(require_workspace_access)`) và kiểm tra chống IDOR (`turn` phải thuộc `thread_id`, `thread` phải thuộc `workspace_id`).
     - Thực hiện **Upsert** theo khóa duy nhất `UNIQUE (user_id, turn_id)`: Nếu chuyên viên chưa bookmark turn này thì tạo mới; nếu đã bookmark thì cập nhật lại `note`.
  2. **`DELETE /api/v1/workspaces/{workspace_id}/threads/{thread_id}/turns/{turn_id}/bookmark` (`status_code=204`):**
     - Xóa bản ghi `Bookmark` của `user.user_id` trên `turn_id` hiện tại.
  3. **`PUT /api/v1/workspaces/{workspace_id}/threads/{thread_id}/turns/{turn_id}/feedback` (`response_model=FeedbackOut`):**
     - Kiểm tra quyền Workspace & chống IDOR cho `thread_id` và `turn_id`.
     - **Ràng buộc nghiệp vụ bắt buộc (UC-09):**
       - Nếu `body.rating == RatingEnum.BAD` và danh sách `body.reasons` rỗng (`len(body.reasons) == 0`): Ném `BadRequestError("Khi đánh giá chưa tốt (BAD), vui lòng chọn ít nhất một mã nguyên nhân lỗi.")`.
       - Nếu `body.rating == RatingEnum.GOOD`: Cho phép `reasons = []`.
     - Thực hiện **Upsert** theo khóa duy nhất `UNIQUE (user_id, turn_id)` vào bảng `feedbacks`.
     - **Đồng bộ điểm đánh giá lên Langfuse (`Observability`):**
       - Gọi `get_telemetry().score(trace_id=str(turn_id), name="analyst_feedback", value=1.0 if body.rating == RatingEnum.GOOD else 0.0, comment=...)` để phục vụ đánh giá chất lượng mô hình.
  4. **`DELETE /api/v1/workspaces/{workspace_id}/threads/{thread_id}/turns/{turn_id}/feedback` (`status_code=204`):**
     - Cho phép chuyên viên rút lại đánh giá trên `turn_id`.
  5. **Quản lý Hội thoại (UC-10 — Đổi tên & Xóa Thread):**
     - `PATCH /api/v1/workspaces/{workspace_id}/threads/{thread_id}` (`ThreadUpdateRequest(title: str)` $\rightarrow$ `ThreadOut`): Đổi tiêu đề cuộc trò chuyện.
     - `DELETE /api/v1/workspaces/{workspace_id}/threads/{thread_id}` (`status_code=204`): Xóa cuộc trò chuyện trong Workspace.

### 3.3. API Tra cứu Tài liệu DMS, Xem Chunk & Trích dẫn trong Workspace (UC-05b & UC-07)
- **Files:**
  - `backend/app/modules/workspace/controllers/workspace_controller.py`
  - `backend/app/modules/workspace/services/workspace_service.py`
  - `backend/app/modules/workspace/dtos/workspace.py`
- **Danh sách API & Logic nghiệp vụ (Tất cả đều bắt buộc `Depends(require_workspace_access)`):**
  1. **`GET /api/v1/workspaces/{workspace_id}/documents` (`response_model=WorkspaceDocumentListResponse`):**
     - Trả về danh sách toàn bộ tài liệu hồ sơ vay thuộc Workspace (`source_documents` join `document_contents`: `doc_id`, `content_id`, `doc_title`, `document_type`, `mime_type`, `file_size_bytes`, `page_count`, `status`, `synced_at`) cùng danh sách văn bản quy định đang có hiệu lực trong Kho tri thức (`knowledge_document_versions`) để chuyên viên nắm toàn cảnh kho tài liệu đối chiếu.
  2. **`GET /api/v1/workspaces/{workspace_id}/documents/search` (`response_model=WorkspaceDocumentSearchResponse`):**
     - Tham số: `q: str`, `scope: Literal["all", "workspace", "knowledge"] = "all"`, `top_k: int = 10`.
     - Tái sử dụng động cơ tìm kiếm lai **True Hybrid Search + Smart Keyword Fallback + Accounting Query Expansion** đã hoàn thiện trong `SearchDocumentsTool` (`backend/app/modules/investigation/tools/search_documents.py`), cô lập 100% trong tập `content_ids` của `workspace_id` và `knowledge`.
     - Trả về danh sách các `DocumentChunk` khớp nhất kèm `doc_title`, `document_type`, `source_scope`, `page_number`, `chunk_text`, `bounding_boxes`, `distance`.
  3. **`GET /api/v1/workspaces/{workspace_id}/documents/{content_id}/chunks` (`response_model=WorkspaceDocumentChunksOut`):**
     - Kiểm tra `content_id` bắt buộc thuộc về `source_documents` của `workspace_id` hiện tại hoặc thuộc `knowledge_document_versions` đang hiệu lực (chống truy cập chéo tài liệu của Workspace khác).
     - Trả về thông tin metadata của tài liệu, toàn bộ danh sách các phân đoạn `DocumentChunk` (sắp xếp theo `page_number ASC, paragraph_index ASC`) và cấu trúc bảng OCR (nếu có trong MinIO `ocr/{content_id}.json`) để trình xem tài liệu trên Frontend có thể hiển thị toàn văn từng trang và cuộn/highlight chính xác tới `chunk_id` hoặc `page_number` được trích dẫn.
  4. **`GET /api/v1/workspaces/{workspace_id}/documents/{content_id}/file`:**
     - Kiểm tra quyền `content_id` thuộc Workspace hoặc Knowledge Base.
     - Trả về luồng dữ liệu file gốc (`StreamingResponse` / `Response` với `Content-Type: application/pdf` hoặc `Content-Disposition: inline`) đọc từ MinIO (`StorageClient.get_object(content.raw_storage_uri)`), hoặc fallback an toàn nếu là dữ liệu chunk seed không có file PDF vật lý trên MinIO.

### 3.4. API Tra cứu Trực tiếp Hệ thống Ngoài CIC & T24 (UC-05a & UC-07)
- **Files:**
  - `backend/app/modules/external_query/controllers/external_query_controller.py`
  - `backend/app/modules/external_query/services/external_query_service.py`
  - `backend/app/modules/external_query/dtos/external_query.py`
- **Danh sách API & Logic nghiệp vụ (Bắt buộc `Depends(require_workspace_access)` & Ghi Audit Log bất biến):**
  1. **`GET /api/v1/workspaces/{workspace_id}/external-queries/context` (`response_model=WorkspaceExternalContextOut`):**
     - Trả về thông tin định danh chuẩn của doanh nghiệp thuộc Workspace hiện tại từ hồ sơ LOS (`company_name`, `tax_code`, `cif_code`, `legal_representative`, `requested_amount`, `facility_type`) để giao diện tự động điền sẵn (pre-fill) mã MST / CIF cho chuyên viên tra cứu nhanh.
  2. **`POST /api/v1/workspaces/{workspace_id}/external-queries/cic` (`response_model=DirectCicQueryOut`):**
     - Đầu vào: `CicQueryRequest(tax_code: str | None = None)`. Nếu không truyền thì mặc định lấy `company.tax_code` của Workspace.
     - **Quy tắc nghiệp vụ UC-05a (Kiểm tra khớp MST & Gắn cờ cảnh báo):**
       - Đối chiếu `lookup_tax_code` với `company.tax_code` của hồ sơ vay trong Workspace và với `report.tax_code` trả về từ `ExternalGateway.cic.get_credit_report(lookup_tax_code)`.
       - Nếu `lookup_tax_code != company.tax_code` hoặc định danh trong báo cáo CIC không khớp tuyệt đối với doanh nghiệp đang thẩm định: Hệ thống trả về cờ `identity_mismatch_warning = True` kèm thông điệp cảnh báo rõ ràng (`warning_message`: *"Cảnh báo chưa xác minh định danh: Mã số thuế tra cứu không khớp với MST của doanh nghiệp trong hồ sơ vay hiện tại"*).
     - **Ghi vết kiểm toán bắt buộc (UC-04 / UC-05a):**
       - Mọi lần gọi (kể cả `SUCCESS`, `NOT_FOUND` hay `FAILED`/`TIMEOUT`) đều bắt buộc ghi 1 bản ghi append-only vào `external_query_records` với `user_id = current_user.user_id`, `run_id = None`, `system_code = "CIC"`, `lookup_key = lookup_tax_code`.
  3. **`POST /api/v1/workspaces/{workspace_id}/external-queries/t24` (`response_model=DirectT24QueryOut`):**
     - Đầu vào: `T24QueryRequest(cif_code: str | None = None, start_date: date | None = None, end_date: date | None = None)`.
     - Kiểm tra ràng buộc `end_date >= start_date` (`ck_eqr_date_range`).
     - Gọi `ExternalGateway.t24.get_accounts(lookup_cif, start=start_date, end=end_date)`, tính toán chỉ số tổng hợp (`total_balance`, `total_credit_transactions`, `total_debit_transactions`, `credit_turnover_12m`), kiểm tra cờ cảnh báo lệch mã `cif_code` so với hồ sơ, và ghi bản ghi kiểm toán bất biến vào `external_query_records` (`user_id = current_user.user_id`, `run_id = None`, `system_code = "T24"`).
  4. **`GET /api/v1/workspaces/{workspace_id}/external-queries` (`response_model=list[ExternalQueryRecordDetailOut]`):**
     - Liệt kê lịch sử các bản ghi truy vấn hệ thống ngoài (`CIC`, `T24`) trong phạm vi `workspace_id` (hỗ trợ lọc theo `system_code` và phân biệt rõ người gọi là **Chuyên viên (`user_id`)** hay **AI Agent (`run_id`)**).
  5. **`GET /api/v1/workspaces/{workspace_id}/external-queries/{record_id}` (`response_model=ExternalQueryRecordDetailOut`):**
     - Lấy chi tiết một bản ghi `ExternalQueryRecord` theo `record_id` (kiểm tra `record.workspace_id == ws.workspace_id`) để phục vụ **UC-07** khi chuyên viên bấm vào mã trích dẫn CIC/T24 trong câu trả lời của AI.

---

## 4. Đặc tả Chi tiết Giao diện Chuyên viên (`frontend/user-app` & `frontend/shared-types`)

### 4.1. Đồng bộ Kiểu dữ liệu Dùng chung (`frontend/shared-types`)
- **Files:**
  - `frontend/shared-types/conversation.ts` *(Cập nhật `TurnOut` bổ sung `evidences`, `bookmark`, `feedback`, `iteration_steps`, `termination_reason`; thêm `BookmarkOut`, `BookmarkCreate`, `FeedbackOut`, `FeedbackCreate`, `ThreadUpdateRequest`)*
  - `frontend/shared-types/investigation.ts` *(Tạo mới — định nghĩa `EnrichedCitationOut`, `EnrichedEvidenceOut`, `CitationSourceType`)*
  - `frontend/shared-types/workspace.ts` *(Cập nhật — định nghĩa `WorkspaceDocumentOut`, `WorkspaceDocumentSearchHitOut`, `WorkspaceDocumentChunksOut`)*
  - `frontend/shared-types/external_query.ts` *(Tạo mới — định nghĩa `WorkspaceExternalContextOut`, `DirectCicQueryOut`, `DirectT24QueryOut`, `ExternalQueryRecordDetailOut`)*
  - `frontend/shared-types/index.ts` *(Re-export toàn bộ types mới)*

### 4.2. Trải nghiệm Xem Bằng chứng & Trích dẫn Nguồn (UC-07 — `CitationInspectorDrawer` & `TurnMessageList`)
- **Files:**
  - `frontend/user-app/src/components/conversation/TurnMessageList.tsx` *(Chỉnh sửa)*
  - `frontend/user-app/src/components/investigation/EvidenceCitationPanel.tsx` *(Tạo mới)*
  - `frontend/user-app/src/components/investigation/CitationInspectorDrawer.tsx` *(Tạo mới)*
- **Thiết kế giao diện & Tương tác:**
  1. **Hiển thị Khối Bằng chứng & Trích dẫn ngay dưới Câu trả lời AI (`EvidenceCitationPanel.tsx`):**
     - Hỗ trợ 2 phần trực quan bên dưới nội dung Markdown của Trợ lý AI:
       - **Danh sách Nguồn Trích dẫn Nhanh (Citation Pills):** Các thẻ bấm được đánh số `[1]`, `[2]`, ... ghi rõ loại nguồn:
         - Với `DOCUMENT_CHUNK`: Icon Tài liệu + Tên tài liệu (`doc_title`) + Badge số trang (`Trang X`) + Nhãn phạm vi (`Hồ sơ vay` hoặc `Quy định nội bộ`).
         - Với `EXTERNAL_RECORD`: Icon Hệ thống ngoài + Badge `CIC` hoặc `T24` + Mã tra cứu (`MST 0101234567` / `CIF000001`).
       - **Accordion Chi tiết Lập luận & Bằng chứng (`Evidences`):** Cho phép chuyên viên mở rộng xem từng nhận định (`extracted_content`), ghi chú suy luận (`reasoning_notes`), độ tin cậy (`confidence_score` hiển thị dạng phần trăm/thanh màu) và đoạn trích nguyên văn (`quote_snippet`).
  2. **Drawer Trình xem Tài liệu gốc & Bản ghi Kiểm toán (`CitationInspectorDrawer.tsx`):**
     - Khi chuyên viên bấm vào bất kỳ mã trích dẫn `[1]`, `[2]` hoặc thẻ `Citation` nào, mở Drawer trượt từ bên phải màn hình (`w-full max-w-2xl`):
       - **Chế độ 1 — Xem Tài liệu & Highlight Đoạn Trích (`DOCUMENT_CHUNK`):**
         - Header hiển thị tên tài liệu, loại tài liệu, phạm vi (`DMS Hồ sơ vay` / `Kho tri thức`), và thanh điều hướng trang (`Trang X / Tổng số trang`).
         - Tab chuyển đổi giữa **Chế độ Văn bản Trích xuất & Highlight** (tự động cuộn tới đúng `page_number` và `chunk_id`, tô sáng màu vàng hổ phách `bg-amber-100/90 border-l-4 border-amber-500` cho đoạn văn bản được trích dẫn kèm hiển thị tọa độ `bounding_boxes`) và **Chế độ Xem Tệp PDF Gốc** (nhúng `<iframe src="/api/v1/.../file#page=X" />` khi tệp PDF vật lý có sẵn trên MinIO).
       - **Chế độ 2 — Xem Bản ghi Kiểm toán CIC / T24 (`EXTERNAL_RECORD`):**
         - Header hiển thị hệ thống nguồn (`Trung tâm Thông tin Tín dụng CIC` hoặc `Core Banking Temenos T24`), mã định danh tra cứu (`lookup_key`), thời điểm truy vấn (`queried_at`), trạng thái (`SUCCESS`), và người khởi tạo (`AI Agent Run` hay `Chuyên viên`).
         - Hiển thị trực quan hóa dữ liệu tài chính theo chuẩn ngân hàng:
           - Nếu là **CIC**: Thẻ Điểm tín dụng & Hạng tín nhiệm (`720 - Hạng A-`), Nhóm nợ hiện tại (`Nhóm 1`..`Nhóm 5`), Tổng dư nợ, Bảng chi tiết dư nợ tại từng TCTD, Nghĩa vụ ngoại bảng (L/C, Bảo lãnh), và Lịch sử các ngân hàng tra cứu gần nhất.
           - Nếu là **T24**: Thẻ Tổng số dư CASA, Doanh số ghi Có 12 tháng (`credit_turnover_12m`), Số ngày quá hạn (`overdue_days`), Danh sách tài khoản & Hạn mức nội bộ, và Bảng sao kê lịch sử giao dịch (`CREDIT` / `DEBIT`).
         - Có nút bật/tắt xem **Raw JSON Payload** nguyên bản lưu trong `external_query_records.response_result`.

### 4.3. Giao diện Đánh dấu Câu hỏi Quan trọng (UC-08) & Đánh giá Phản hồi (UC-09)
- **Files:**
  - `frontend/user-app/src/components/conversation/BookmarkModal.tsx` *(Tạo mới)*
  - `frontend/user-app/src/components/conversation/FeedbackModal.tsx` *(Tạo mới)*
  - `frontend/user-app/src/components/conversation/TurnMessageList.tsx` *(Chỉnh sửa)*
  - `frontend/user-app/src/pages/workspaces/workspace.tsx` *(Chỉnh sửa)*
- **Thiết kế giao diện & Tương tác:**
  1. **Thanh Công cụ Tương tác dưới mỗi Bong bóng AI (`Turn Action Bar`):**
     - Chỉ hiển thị trên các lượt hỏi đáp đã kết thúc (`COMPLETED`, `OUT_OF_SCOPE`):
       - **Nút Sao chép (`Copy`):** Sao chép nhanh nội dung câu trả lời.
       - **Nút Đánh dấu (`Bookmark` — UC-08):**
         - Nếu chưa lưu: Hiển thị icon `Bookmark` viền mảnh *"Lưu đánh dấu"*. Khi bấm vào sẽ mở `BookmarkModal.tsx` cho phép nhập ghi chú thẩm định (`note`, tùy chọn) và lưu.
         - Nếu đã lưu: Hiển thị icon `BookmarkCheck` tô màu vàng hổ phách nổi bật *"Đã đánh dấu"* kèm preview ghi chú; bấm vào cho phép sửa ghi chú hoặc gỡ đánh dấu.
       - **Cụm nút Đánh giá (`ThumbsUp` / `ThumbsDown` — UC-09):**
         - Bấm **Tốt (`GOOD` - `ThumbsUp`)**: Gọi ngay API `PUT /feedback` với `rating: 'GOOD'`, đổi nút sang trạng thái active màu xanh ngọc (`emerald`).
         - Bấm **Chưa tốt (`BAD` - `ThumbsDown`)**: Mở hộp thoại `FeedbackModal.tsx` yêu cầu chuyên viên chọn ít nhất 1 trong **10 mã lỗi chuẩn hóa (`FeedbackReason`)**:
           1. `WRONG_CITATION` — *Trích dẫn sai nguồn / sai trang*
           2. `HALLUCINATED_EVIDENCE` — *Bịa đặt bằng chứng / số liệu (Hallucination)*
           3. `MISSING_EVIDENCE` — *Bỏ sót tài liệu / bằng chứng quan trọng*
           4. `OUTDATED_SOURCE` — *Sử dụng văn bản / dữ liệu đã hết hiệu lực*
           5. `CALCULATION_ERROR` — *Sai sót trong tính toán chỉ số tài chính*
           6. `WRONG_SCOPE_AGGREGATION` — *Gộp nhầm phạm vi kỳ báo cáo / đơn vị*
           7. `UNJUSTIFIED_REASONING` — *Lập luận thiếu căn cứ thuyết phục*
           8. `POLICY_VIOLATION` — *Áp dụng sai quy định / chính sách tín dụng*
           9. `CONTRADICTORY_CONCLUSION` — *Kết luận mâu thuẫn với bằng chứng trích xuất*
           10. `OTHER` — *Nguyên nhân khác*
         - Kèm ô nhập nhận xét chi tiết (`comment`). Nút "Gửi phản hồi" chỉ được bật khi đã chọn $\ge 1$ mã lỗi.
  2. **Nâng cấp Tab `Đánh dấu` tại Màn hình Workspace Overview (`workspace.tsx`):**
     - Bổ sung ô tìm kiếm nhanh trong danh sách Đánh dấu (lọc theo câu hỏi, câu trả lời, ghi chú).
     - Mỗi thẻ Bookmark có nút **"Mở trong cuộc trò chuyện"** $\rightarrow$ điều hướng tới `/workspaces/:workspaceId/threads/:threadId?turnId=:turnId` và tự động cuộn + nháy sáng lượt hỏi đáp đó, cùng nút **Sửa ghi chú** và **Xóa đánh dấu** trực tiếp.

### 4.4. Giao diện Tìm kiếm Tài liệu DMS (UC-05b) & Tra cứu Trực tiếp CIC / T24 (UC-05a)
- **Files:**
  - `frontend/user-app/src/components/workspace/WorkspaceDocumentsTab.tsx` *(Tạo mới — UC-05b)*
  - `frontend/user-app/src/components/workspace/DirectExternalQueryTab.tsx` *(Tạo mới — UC-05a)*
  - `frontend/user-app/src/services/external-query.service.ts` *(Tạo mới)*
  - `frontend/user-app/src/services/workspace.service.ts` *(Chỉnh sửa — thêm các hàm gọi API documents & threads)*
  - `frontend/user-app/src/pages/workspaces/workspace.tsx` *(Chỉnh sửa — mở rộng từ 2 Tab lên 4 Tab công cụ hoàn chỉnh)*
- **Thiết kế giao diện & Tương tác:**
  1. **Tab 3 — `Tài liệu & Tra cứu DMS` (`WorkspaceDocumentsTab.tsx` — UC-05b):**
     - **Khung Tìm kiếm Tài liệu Thông minh:** Ô nhập từ khóa tìm kiếm trong tài liệu hồ sơ vay & quy định nội bộ (bộ lọc phạm vi: *Tất cả*, *Tài liệu Hồ sơ vay DMS*, *Kho quy định nội bộ*). Kết quả trả về hiển thị từng đoạn trích (`chunk_text`) có tô đậm từ khóa khớp, tên tài liệu, số trang, và nút **"Xem trang tài liệu"** mở ngay `CitationInspectorDrawer` tại trang đó.
     - **Danh mục Tài liệu trong Workspace:** Bảng/Lưới hiển thị toàn bộ tài liệu `SourceDocument` của hồ sơ vay và tài liệu `Knowledge Base` đang hiệu lực (kèm loại tài liệu, số trang, trạng thái `INDEXED`, dung lượng). Bấm vào bất kỳ tài liệu nào sẽ mở `CitationInspectorDrawer` để đọc toàn bộ nội dung từng trang.
  2. **Tab 4 — `Tra cứu CIC & T24` (`DirectExternalQueryTab.tsx` — UC-05a):**
     - Tự động nạp thông tin định danh doanh nghiệp từ LOS (`company_name`, `tax_code`, `cif_code`) và điền sẵn vào form tra cứu.
     - **Phân khu 1 — Tra cứu Báo cáo Tín dụng CIC:**
       - Ô nhập Mã số thuế (`tax_code`) + nút **"Tra cứu CIC"**.
       - Nếu chuyên viên nhập một MST khác với MST của doanh nghiệp trong hồ sơ, hiển thị **Banner Cảnh báo Định danh màu cam/đỏ (UC-05a)**: *"Cảnh báo: Mã số thuế tra cứu không khớp với MST doanh nghiệp của Workspace hiện tại. Dữ liệu chỉ mang tính tham khảo chéo và đã được ghi nhận vào nhật ký kiểm toán."*
       - Hiển thị bảng báo cáo CIC chi tiết (Điểm tín dụng, Hạng tín nhiệm, Nhóm nợ, Tổng dư nợ, Danh sách khoản vay tại các TCTD, Cam kết ngoại bảng L/C, Lịch sử tra cứu 60 ngày).
     - **Phân khu 2 — Tra cứu Core Banking Temenos T24:**
       - Ô nhập Mã khách hàng (`cif_code`), bộ chọn Từ ngày (`start_date`) – Đến ngày (`end_date`) + nút **"Tra cứu T24"**.
       - Hiển thị tổng hợp số dư CASA, Doanh số ghi Có 12 tháng (`credit_turnover_12m`), danh sách tài khoản/hợp đồng vay nội bộ và bảng sao kê giao dịch (`CREDIT` / `DEBIT`).
     - **Phân khu 3 — Nhật ký Truy vấn Nguồn ngoài của Workspace:**
       - Danh sách các lần tra cứu CIC/T24 gần nhất trong Workspace (ghi rõ do `Chuyên viên` hay `AI Agent` thực hiện, thời gian, trạng thái), bấm vào để xem lại kết quả trong `CitationInspectorDrawer`.

### 4.5. Nâng cấp Quản lý Hội thoại & Hiển thị Tiến trình Đa bước ReAct (UC-06 & UC-10)
- **Files:**
  - `frontend/user-app/src/components/conversation/ThreadHeader.tsx` *(Chỉnh sửa)*
  - `frontend/user-app/src/components/conversation/TurnMessageList.tsx` *(Chỉnh sửa)*
  - `frontend/user-app/src/components/workspace/WorkspaceSidebar.tsx` *(Chỉnh sửa)*
  - `frontend/user-app/src/stores/conversation.store.ts` *(Chỉnh sửa)*
- **Nội dung nâng cấp:**
  1. **Hiển thị Tiến trình Điều tra Đa bước ReAct (`TurnMessageList.tsx` & `conversation.store.ts`):**
     - Cập nhật parser Markdown hỗ trợ thêm **Markdown Table (`| Col 1 | Col 2 |`)** và **Heading (`###`)** để hiển thị đẹp các bảng đối chiếu số liệu BCTC / CIC / T24 do AI tổng hợp.
     - Lưu danh sách các bước `stepsLog: Array<{ step: number; phase: string; message: string }>` trong quá trình stream SSE để chuyên viên thấy rõ chuỗi hành động của Agent (VD: *Bước 1: Đang liệt kê danh mục tài liệu... $\rightarrow$ Bước 2: Đang tìm kiếm BCTC & Quy định... $\rightarrow$ Bước 3: Đang tra cứu CIC... $\rightarrow$ Bước 4: Đang tính toán chỉ số tài chính...*).
     - Thay nhãn cứng `"Mô phỏng"` trên `ThreadHeader.tsx` và `"Điều tra AI (Bước 0)"` trên `TurnMessageList.tsx` bằng nhãn thực tế: `"Trợ lý Thẩm định ReAct AI"` và `"Điều tra AI (N bước)"` (kèm badge `termination_reason` như `Đủ bằng chứng`, `Thiếu căn cứ`, `Chạm giới hạn bước`).
  2. **Quản lý Hội thoại (UC-10):**
     - Cho phép bấm sửa trực tiếp tiêu đề cuộc trò chuyện (Inline Rename) ngay trên `ThreadHeader.tsx` và xóa cuộc trò chuyện (kèm hộp thoại xác nhận).
     - Bổ sung thanh tìm kiếm nhanh cuộc trò chuyện trong Tab `Cuộc trò chuyện` của `workspace.tsx`.

---

## 5. Danh sách File Dự kiến Tạo mới / Chỉnh sửa (File Inventory)

### 5.1. Backend (`backend/`)
1. `backend/app/modules/investigation/dtos/investigation.py` *(Chỉnh sửa — bổ sung `EnrichedCitationOut`, `EnrichedEvidenceOut`)*
2. `backend/app/modules/investigation/services/investigation_service.py` *(Chỉnh sửa — bổ sung hàm `enrich_evidences_for_runs` truy vấn batch thông tin `DocumentChunk` + `SourceDocument`/`KnowledgeDocumentVersion` và `ExternalQueryRecord` cho danh sách turns)*
3. `backend/app/modules/conversation/dtos/conversation.py` *(Chỉnh sửa — mở rộng `TurnOut` chứa `evidences`, `bookmark`, `feedback`, `iteration_steps`, `termination_reason`; thêm `ThreadUpdate`)*
4. `backend/app/modules/conversation/repositories/conversation_repository.py` *(Chỉnh sửa — bổ sung batch load bookmarks/feedbacks theo danh sách `turn_ids`, update/delete thread, upsert/delete bookmark & feedback)*
5. `backend/app/modules/conversation/services/conversation_service.py` *(Chỉnh sửa — tích hợp nạp `evidences`, `bookmark`, `feedback` vào `TurnOut`; triển khai `upsert_bookmark`, `delete_bookmark`, `upsert_feedback` kèm Langfuse score, `delete_feedback`, `update_thread`, `delete_thread`)*
6. `backend/app/modules/conversation/controllers/conversation_controller.py` *(Chỉnh sửa — mở các endpoints `PATCH/DELETE /threads/{thread_id}`, `PUT/DELETE .../bookmark`, `PUT/DELETE .../feedback`)*
7. `backend/app/modules/workspace/dtos/workspace.py` *(Chỉnh sửa — bổ sung DTOs cho danh sách tài liệu Workspace, kết quả tìm kiếm tài liệu DMS và chi tiết chunks của tài liệu)*
8. `backend/app/modules/workspace/services/workspace_service.py` *(Chỉnh sửa — bổ sung các phương thức read-only cho Analyst: `list_workspace_documents`, `search_workspace_documents`, `get_document_chunks_for_workspace`, `get_document_raw_file_for_workspace`)*
9. `backend/app/modules/workspace/controllers/workspace_controller.py` *(Chỉnh sửa — mở các endpoints `GET /workspaces/{id}/documents`, `/documents/search`, `/documents/{content_id}/chunks`, `/documents/{content_id}/file`)*
10. `backend/app/modules/external_query/dtos/external_query.py` *(Chỉnh sửa — bổ sung `WorkspaceExternalContextOut`, `CicQueryRequest`, `T24QueryRequest`, `DirectCicQueryOut`, `DirectT24QueryOut`, `ExternalQueryRecordDetailOut`)*
11. `backend/app/modules/external_query/services/external_query_service.py` *(Chỉnh sửa — triển khai `get_workspace_external_context`, `query_cic_direct`, `query_t24_direct`, `list_workspace_records`, `get_workspace_record_detail`)*
12. `backend/app/modules/external_query/controllers/external_query_controller.py` *(Chỉnh sửa — mở các endpoints `GET /context`, `POST /cic`, `POST /t24`, `GET /`, `GET /{record_id}`)*
13. `backend/tests/unit/test_w9_analyst_features.py` *(Tạo mới — bộ unit test kiểm thử đầy đủ UC-05a, UC-05b, UC-07, UC-08, UC-09, UC-10)*

### 5.2. Frontend (`frontend/shared-types` & `frontend/user-app`)
1. `frontend/shared-types/investigation.ts` *(Tạo mới)*
2. `frontend/shared-types/external_query.ts` *(Tạo mới)*
3. `frontend/shared-types/conversation.ts`, `workspace.ts`, `index.ts` *(Chỉnh sửa)*
4. `frontend/user-app/src/services/conversation.service.ts` *(Chỉnh sửa — thêm `updateThread`, `deleteThread`, `upsertBookmark`, `deleteBookmark`, `upsertFeedback`, `deleteFeedback`)*
5. `frontend/user-app/src/services/workspace.service.ts` *(Chỉnh sửa — thêm `listDocuments`, `searchDocuments`, `getDocumentChunks`, `getDocumentFileUrl`)*
6. `frontend/user-app/src/services/external-query.service.ts` *(Tạo mới — thêm `getContext`, `queryCic`, `queryT24`, `listRecords`, `getRecordDetail`)*
7. `frontend/user-app/src/stores/conversation.store.ts` & `workspace.store.ts` *(Chỉnh sửa — đồng bộ state cho bookmark, feedback, đổi tên/xóa thread và log các bước điều tra ReAct)*
8. `frontend/user-app/src/components/investigation/EvidenceCitationPanel.tsx` *(Tạo mới — hiển thị thẻ trích dẫn & bằng chứng dưới câu trả lời AI)*
9. `frontend/user-app/src/components/investigation/CitationInspectorDrawer.tsx` *(Tạo mới — trình xem tài liệu gốc + highlight trang/đoạn trích & trình xem payload kiểm toán CIC/T24)*
10. `frontend/user-app/src/components/conversation/BookmarkModal.tsx` *(Tạo mới — modal lưu và chỉnh sửa ghi chú đánh dấu)*
11. `frontend/user-app/src/components/conversation/FeedbackModal.tsx` *(Tạo mới — modal đánh giá `BAD` với 10 mã lỗi chuẩn hóa `FeedbackReason`)*
12. `frontend/user-app/src/components/workspace/WorkspaceDocumentsTab.tsx` *(Tạo mới — giao diện tìm kiếm & duyệt tài liệu DMS / Knowledge Base theo UC-05b)*
13. `frontend/user-app/src/components/workspace/DirectExternalQueryTab.tsx` *(Tạo mới — giao diện tra cứu trực tiếp CIC & T24 theo UC-05a)*
14. `frontend/user-app/src/components/conversation/TurnMessageList.tsx`, `ThreadHeader.tsx`, `WorkspaceSidebar.tsx`, `pages/workspaces/workspace.tsx`, `pages/workspaces/thread.tsx` *(Chỉnh sửa — tích hợp toàn bộ tính năng UC-05a, UC-05b, UC-07, UC-08, UC-09, UC-10)*

---

## 6. Tiêu chí Nghiệm thu & Kịch bản Kiểm thử Tuần 9 (Acceptance Criteria)

1. **Nghiệm thu UC-07 (Xem Bằng chứng & Trích dẫn Đa hình):**
   - Sau khi AI trả lời một câu hỏi thẩm định (VD: đối chiếu vốn điều lệ, dư nợ CIC và dòng tiền T24 của *Công ty Cổ phần Thép Hoà Bình*), ngay dưới bong bóng trả lời xuất hiện danh sách các thẻ trích dẫn `[1]`, `[2]`... và khung chi tiết lập luận (`Evidence`).
   - Bấm vào trích dẫn tài liệu (`DOCUMENT_CHUNK`) $\rightarrow$ Mở `CitationInspectorDrawer`, tự động nhảy tới đúng số trang (`page_number`) và tô sáng (`highlight`) đúng đoạn văn bản trích dẫn.
   - Bấm vào trích dẫn hệ thống ngoài (`CIC` / `T24`) $\rightarrow$ Mở `CitationInspectorDrawer`, hiển thị đầy đủ thông tin kiểm toán, bảng chi tiết dư nợ CIC hoặc sao kê/doanh số T24 và raw JSON payload tại thời điểm truy vấn.
2. **Nghiệm thu UC-08 (Quản lý Đánh dấu / Saved Q&A):**
   - Chuyên viên bấm nút **Đánh dấu** dưới câu trả lời AI $\rightarrow$ Nhập ghi chú trong `BookmarkModal` $\rightarrow$ Lưu thành công, nút đổi sang trạng thái *"Đã đánh dấu"* kèm hiển thị ghi chú.
   - Quay lại màn hình Workspace Overview $\rightarrow$ Mở Tab **Đánh dấu** $\rightarrow$ Thấy ngay mục vừa lưu, có thể tìm kiếm theo từ khóa, sửa ghi chú, xóa đánh dấu, hoặc bấm **"Mở trong cuộc trò chuyện"** để nhảy thẳng tới đúng lượt hỏi đáp đó.
3. **Nghiệm thu UC-09 (Đánh giá Câu trả lời & Đồng bộ Langfuse):**
   - Bấm nút `ThumbsUp` (`GOOD`) $\rightarrow$ Ghi nhận đánh giá tích cực ngay lập tức.
   - Bấm nút `ThumbsDown` (`BAD`) $\rightarrow$ Mở `FeedbackModal`, nếu chưa chọn mã lỗi `FeedbackReason` nào thì không cho gửi (Backend cũng chặn `400 Bad Request` nếu gọi API thiếu `reasons`); sau khi chọn mã lỗi (VD: `WRONG_CITATION`, `CALCULATION_ERROR`) và nhập nhận xét $\rightarrow$ Lưu thành công vào bảng `feedbacks` và gửi score về Langfuse Trace `turn_id`.
4. **Nghiệm thu UC-05b (Tìm kiếm & Xem Tài liệu DMS trong Workspace):**
   - Tại Tab **Tài liệu & Tra cứu DMS**, chuyên viên xem được danh sách toàn bộ tài liệu của hồ sơ vay và quy định nội bộ; gõ từ khóa (VD: `"vốn góp thực tế"`, `"Phố Nối A"`, `"LTV"`) $\rightarrow$ Hiển thị các đoạn trích khớp nhất kèm số trang $\rightarrow$ Bấm vào mở trình xem tài liệu ngay tại trang tương ứng.
5. **Nghiệm thu UC-05a (Tra cứu Trực tiếp CIC / T24 & Cảnh báo Định danh):**
   - Tại Tab **Tra cứu CIC & T24**, form tự động điền MST (`0101234567`) và CIF (`CIF000001`) của doanh nghiệp trong Workspace.
   - Bấm **Tra cứu CIC** hoặc **Tra cứu T24** $\rightarrow$ Hiển thị báo cáo trực quan và tự động tạo bản ghi mới trong `external_query_records` với `user_id` của chuyên viên.
   - Khi thử nhập một MST khác với MST của hồ sơ vay (VD: `0309876543`) $\rightarrow$ Hệ thống hiển thị rõ **Cảnh báo chưa xác minh định danh (Identity Mismatch Warning)** đúng đặc tả UC-05a.
6. **Nghiệm thu UC-10 & Chất lượng Mã nguồn:**
   - Đổi tên cuộc trò chuyện, xóa cuộc trò chuyện và tìm kiếm cuộc trò chuyện hoạt động mượt mà, đồng bộ tức thời với `WorkspaceSidebar`.
   - Backend vượt qua 100% `ruff check app tests` và `pytest`.
   - Frontend `frontend/user-app` vượt qua 100% `npm run lint` và `npm run build` với strict TypeScript (0 errors).
