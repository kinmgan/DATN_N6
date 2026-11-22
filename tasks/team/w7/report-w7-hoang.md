# Báo Cáo Điều Tra & Đối Chiếu Thực Thi Tuần 7 — Nhánh `dev/hoang`

**Người thực hiện task:** Nguyễn Đắc Hoàng (`NguyenDacHoang08`)  
**Tài liệu đặc tả đối chiếu:** [`task-w7-hoang.md`](file:///c:/Users/ngant/DATN_N6/tasks/team/w7/task-w7-hoang.md)  
**Phạm vi điều tra:** Luồng xử lý bất đồng bộ ARQ Worker (`CREATED` $\rightarrow$ `READY`), Cơ chế báo cáo tiến trình & SSE Realtime, Hiển thị tiến trình trên Admin Portal, và Xử lý lỗi / Phục hồi (Retry / Reaper).

**Lịch sử Commit Tuần 7 được điều tra trên nhánh `dev/hoang`:**
- `f6bb98a` *(10/11/2026)*: `feat(backend): enhance OCR pipeline and decouple async DMS document ingestion`
- `e022a01` *(14/11/2026)*: `feat(credit,admin-app): add realtime SSE notifications when worker finishes workspace readiness`
- `f3a53de` *(17/11/2026)*: `feat(credit,workers,admin-app): add document progress tracking, retry endpoint, and OCR/worker updates`

---

## 1. Tổng Quan Quyết Định Kiến Trúc Của Hoàng (Architectural Decisions)

Trong Mục 4 của [`task-w7-hoang.md`](file:///c:/Users/ngant/DATN_N6/tasks/team/w7/task-w7-hoang.md#L73-L86), đề bài để mở cho Hoàng tự chọn phương án kỹ thuật. Qua điều tra mã nguồn, Hoàng đã chốt **5 quyết định thiết kế cốt lõi** rất sạch và không phá vỡ schema CSDL hiện tại:

| Bài toán thiết kế | Phương án Hoàng đã lựa chọn & triển khai | Đánh giá kỹ thuật |
| :--- | :--- | :--- |
| **1. Kiến trúc Job ở Worker** | **Tách 2 tầng Job (Decoupled Fan-out):**<br>- Job 1 (`sync_dms`): Chỉ đồng bộ danh mục từ DMS + tải file vật lý lên MinIO + tạo `DocumentContent` (dedupe SHA-256). Sau khi **COMMIT DB** mới fan-out đẩy từng `content_id` thành các job `ingest_document` độc lập.<br>- Job 2 (`ingest_document`): Xử lý nặng (OCR $\rightarrow$ Table/Layout $\rightarrow$ Chunk $\rightarrow$ Embed) song song cho từng file. | **Rất tốt.** Tránh 1 job khổng lồ giữ transaction lâu hoặc 1 file lỗi làm rollback toàn bộ các file đã tải của hồ sơ. |
| **2. Lưu trữ trạng thái tiến trình & lỗi** | **Không sửa `schema.sql` / Không thêm bảng hay cột lỗi vào PostgreSQL.**<br>- Trạng thái bền vững của từng file dựa trên cột `DocumentContent.status` sẵn có (`PENDING`, `TEXT_EXTRACTED`, `INDEXED`, `FAILED`).<br>- Thông tin bước chạy tạm thời (`step`) và chuỗi báo lỗi chi tiết (`error_message`) được lưu trên **Redis Key-Value có TTL 24h (`86400s`)**: `credit:ws_sync:{ws_id}`, `credit:doc_error:{id}`, và heartbeat `credit:ingest_hb:{cid}`. | **Hợp lý & An toàn.** Không gây xung đột migration DB với nhánh của thành viên khác, vẫn hiển thị được lỗi chi tiết cho từng file kể cả khi F5 trang. |
| **3. Cơ chế truyền tin Realtime về Admin** | **Kết hợp Redis Pub/Sub + Server-Sent Events (SSE) + REST Hydration:**<br>- Worker bắn sự kiện (`workspace_progress`, `workspace_ready`, `workspace_failed`) vào kênh Redis `credit:workspace_events`.<br>- Backend mở endpoint `GET /api/v1/credit/applications/events` (SSE) đẩy về Admin.<br>- Khi Admin mở lại trang hoặc F5, REST API `GET /credit/applications` tự động gộp dữ liệu từ PostgreSQL + Redis state để không mất tiến độ. | **Chuẩn mực.** Đảm bảo vừa cập nhật tức thời không cần F5, vừa giữ nguyên trạng thái khi reload trang. |
| **4. Chính sách Partial Failure (Lỗi một phần)** | **Fail-Soft (Ưu tiên tính sẵn sàng):**<br>- Khi `pending == 0` (mọi file đã chạy xong):<br>  + Nếu có **$\ge 1$ tài liệu `INDEXED`** (ví dụ 4/5 file thành công, 1 file lỗi): Workspace **vẫn chuyển sang `READY`** để chuyên viên làm việc, nhưng đính kèm cờ `has_failures = True` và cảnh báo vàng `⚠ 1 tệp lỗi` cho Admin xử lý lại file hỏng.<br>  + Nếu **100% tài liệu lỗi (`indexed == 0` và `failed > 0`)** hoặc sập kết nối DMS: Workspace **giữ nguyên ở `CREATED`**, phát sự kiện `workspace_failed` và hiển thị badge đỏ `WS: ERROR`. | **Thực tế.** Không chặn đứng công việc của Chuyên viên chỉ vì 1 tài liệu phụ bị hỏng định dạng. |
| **5. Cơ chế Phục hồi (Retry & Stuck Reaper)** | **3 lớp bảo vệ:**<br>1. **Auto-retry ở ARQ Worker:** Tối đa `MAX_TRIES = 3` với giãn cách tuyến tính `30s * job_try` cho lỗi tạm thời (mạng, OCR engine bận); lỗi vĩnh viễn (file hỏng/sai định dạng) đánh `FAILED` ngay không retry vô ích.<br>2. **Cron Reaper (`reap_stuck_ingests`):** Chạy mỗi 15 phút dọn các file kẹt `PENDING`/`TEXT_EXTRACTED` quá 180s mà mất heartbeat Redis.<br>3. **Manual Retry từ Admin UI:** Hỗ trợ **Thử lại toàn bộ hồ sơ** hoặc **Thử lại đúng 1 tài liệu lỗi (`doc_id`)** qua cờ `force=True` (bỏ qua khóa `job_id` trùng của ARQ). | **Chặt chẽ.** Giải quyết triệt để trường hợp worker tắt đột ngột hoặc kẹt job. |

---

## 2. Sơ Đồ Luồng Hoạt Động End-to-End (Theo Code Thực Tế)

```mermaid
sequenceDiagram
    autonumber
    participant Admin as Admin UI (React)
    participant API as FastAPI (Credit / Workspace)
    participant DB as PostgreSQL
    participant Redis as Redis (ARQ + State + PubSub)
    participant WSync as ARQ Worker (sync_dms)
    participant WIngest as ARQ Worker (ingest_document)
    participant Ext as DMS (R2/Mock) & MinIO & OCR/Embed

    Admin->>API: Mở trang /applications -> GET /api/v1/credit/applications/events (Mở kết nối SSE)
    API->>Redis: SUBSCRIBE "credit:workspace_events"

    Admin->>API: Nhấn "Tiếp nhận & Xử lý hồ sơ" -> POST /credit/applications/{app_id}/process
    API->>DB: Tạo Workspace(CREATED) + WorkspaceAssignment(ASSIGNED) + Gán workspace_id cho SourceDocument
    API->>Redis: SET credit:ws_sync:{ws_id} ("Đang khởi tạo và đồng bộ tài liệu...")
    API->>Redis: ENQUEUE sync_dms (job_id="sync_dms:{ws_id}")
    API-->>Admin: 200 OK (workspace_status=CREATED)

    rect rgb(245, 247, 250)
    Note over WSync,Ext: Giai đoạn 1: Đồng bộ DMS & Lưu trữ Vật lý (sync_dms.py)
    Redis->>WSync: Consume SyncDmsPayload
    WSync->>Redis: SET ws_sync + PUBLISH workspace_progress ("Đang đồng bộ danh mục tài liệu...")
    WSync->>Ext: gateway.dms.list_documents(app_id)
    WSync->>DB: Đối chiếu & INSERT SourceDocument còn thiếu (chuẩn hóa key chống trùng)
    loop Từng SourceDocument chưa có content_id (idx / total)
        WSync->>Redis: PUBLISH workspace_progress ("Đang tải tệp (idx/total): {doc_title}")
        WSync->>Ext: gateway.dms.download() -> ContentService.store_file() (SHA-256 dedupe -> MinIO)
        alt Tải & Lưu thành công
            WSync->>DB: Gán source_doc.content_id = content.content_id
            WSync->>Redis: DEL credit:doc_error:{doc_id}
        else Lỗi tải file từ DMS
            WSync->>Redis: SET credit:doc_error:{doc_id} ("Không thể tải tệp tài liệu...")
        end
    end
    WSync->>DB: Kiểm tra trạng thái DocumentContent -> Lọc danh sách to_ingest + COMMIT
    loop Từng content_id trong to_ingest
        WSync->>Redis: ENQUEUE ingest_document (job_id="ingest:{cid}", hoặc None nếu force=True)
    end
    end

    rect rgb(254, 249, 231)
    Note over WIngest,Ext: Giai đoạn 2: Bóc tách OCR, Chunking & Embedding song song (ingest_document.py)
    Redis->>WIngest: Consume IngestDocumentPayload(content_id)
    WIngest->>Redis: SET credit:ingest_hb:{cid} = "try:1" (TTL 180s)
    WIngest->>Ext: Tải raw bytes từ MinIO -> OcrEngine.extract() (cập nhật heartbeat "page:x/y")
    WIngest->>Ext: Lưu ocr/{cid}.json (tọa độ + bảng) & ocr/{cid}.txt lên MinIO
    WIngest->>DB: UPDATE DocumentContent(status=TEXT_EXTRACTED, page_count=...)
    WIngest->>Ext: chunk_blocks() -> OpenAICompatEmbedder.embed() (1024 chiều)
    WIngest->>DB: DELETE chunks cũ & INSERT DocumentChunk mới + UPDATE DocumentContent(status=INDEXED) + COMMIT
    WIngest->>Redis: DEL credit:doc_error:{cid} & DEL credit:ingest_hb:{cid}
    end

    rect rgb(235, 248, 242)
    Note over WIngest,Admin: Giai đoạn 3: Kiểm tra Điều kiện Hoàn tất (_refresh_workspace_readiness)
    WIngest->>DB: Đếm (total, indexed, failed, pending) của Workspace
    alt pending > 0 (Còn tài liệu đang chạy)
        WIngest->>Redis: SET ws_sync + PUBLISH workspace_progress ("Đang xử lý tài liệu (done/total)")
    else pending == 0 & indexed > 0 (Hoàn tất toàn bộ hoặc Partial Failure)
        WIngest->>DB: UPDATE Workspace(status = READY) + COMMIT
        WIngest->>Redis: SET ws_sync + PUBLISH workspace_ready (has_failures = failed > 0)
    else pending == 0 & indexed == 0 & failed > 0 (Total Failure - Lỗi 100%)
        WIngest->>Redis: SET ws_sync + PUBLISH workspace_failed (Giữ Workspace ở CREATED)
    end
    Redis-->>API: Nhận message từ Pub/Sub
    API-->>Admin: SSE Frame: data: {"type": "workspace_progress" | "workspace_ready" | "workspace_failed", ...}
    Admin->>Admin: Tự động cập nhật Badge, ProgressBar (x/y) & gọi fetchDetail(silent=true) làm mới danh sách file
    end
```

---

## 3. Phân Tích Chi Tiết Từng Hạng Mục Theo Đặc Tả `task-w7-hoang.md`

### 3.1. Hạng mục 1: Luồng Xử lý Task tại Worker (`CREATED` $\rightarrow$ `READY`)

#### A. Luồng `sync_dms` ([`backend/app/workers/tasks/sync_dms.py`](file:///c:/Users/ngant/DATN_N6/backend/app/workers/tasks/sync_dms.py#L73-L384))
1. **Nhận Payload & Định vị Workspace:**
   - Nhận `SyncDmsPayload(workspace_id, application_id, triggered_by, force)`.
   - Tự động suy diễn chéo: nếu truyền `workspace_id` thì lấy `app_id = ws.credit_application_id`; nếu chỉ truyền `application_id` thì truy vấn ngược ra `Workspace`.
2. **Đồng bộ danh mục tài liệu chống trùng lặp (`_normalize_doc_key` & `_canonical_source_url`):**
   - Gọi `gateway.dms.list_documents(app_id)`.
   - Chuẩn hóa đường dẫn URI/key qua `resolve_r2_location` để so khớp với các `SourceDocument` đã có trong DB (do bước `sync_los` tạo sẵn trước đó). Chỉ `INSERT` các tài liệu chưa tồn tại.
3. **Tải nội dung vật lý & Chống trùng SHA-256 (`ContentService.store_file`):**
   - Duyệt từng `SourceDocument` chưa có `content_id`.
   - Phát sự kiện `workspace_progress`: `"Đang tải tệp (i/N): {doc_title}"`.
   - Tải bytes từ DMS (`gateway.dms.download`), tính mã băm **SHA-256** trong [`content_service.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/knowledge/services/content_service.py#L22-L46):
     - Nếu `content_hash` đã tồn tại trong `document_contents` $\rightarrow$ tái sử dụng ngay `content_id` cũ (không upload lại lên MinIO, không cần OCR lại nếu đã `INDEXED`).
     - Nếu là file mới $\rightarrow$ lưu lên MinIO tại `raw/{content_id}/{safe_filename}` và tạo bản ghi `DocumentContent(status=PENDING)`.
4. **Quy tắc "Commit trước, Enqueue sau" (Tránh Race Condition giữa DB và Worker):**
   - Gom danh sách `to_ingest`:
     - Chế độ thường (`force=False`): chỉ lấy các `content_id` chưa nằm trong `(INDEXED, FAILED)`.
     - Chế độ chạy lại (`force=True` khi Admin bấm Retry): lấy tất cả các `content_id` có `status != INDEXED` (bao gồm cả các file `FAILED`).
   - Đánh giá ngay trạng thái Workspace tại bước `sync_dms`: Nếu tất cả tài liệu đều trùng SHA-256 với file đã `INDEXED` từ trước (`to_ingest` rỗng và `indexed_docs > 0`), `sync_dms` chuyển thẳng `ws.status = WorkspaceStatus.READY` ngay lập tức mà không cần đợi worker thứ hai.
   - **Sau khi khối `async with session_scope() as session:` kết thúc (đã `COMMIT` xuống PostgreSQL)**, vòng lặp ở dòng [`L371-L384`](file:///c:/Users/ngant/DATN_N6/backend/app/workers/tasks/sync_dms.py#L371-L384) mới gọi `enqueue_job_payload(IngestDocumentPayload(content_id=cid, force=job.force))`. Điều này đảm bảo khi `ingest_document` bắt đầu chạy, bản ghi `DocumentContent` chắc chắn đã hiển thị trong DB.

#### B. Luồng `ingest_document` & Chốt trạng thái `_refresh_workspace_readiness` ([`backend/app/workers/tasks/ingest_document.py`](file:///c:/Users/ngant/DATN_N6/backend/app/workers/tasks/ingest_document.py#L87-L321))
1. **Heartbeat theo từng trang OCR:**
   - Trước khi chạy, đặt Redis key `credit:ingest_hb:{cid} = "try:{job_try}"` với TTL `180s`.
   - Tạo callback `_build_progress_listener(cid)`: cứ mỗi khi PyMuPDF/PaddleOCR xử lý xong 1 trang (`on_page(page_no, total_pages)`), thread OCR gọi `loop.call_soon_threadsafe` để gia hạn heartbeat `credit:ingest_hb:{cid} = "page:{page_no}/{total_pages}"` (TTL 180s). Nhờ vậy, tài liệu dài nhiều trang đang OCR thật sẽ không bao giờ bị hiểu nhầm là treo.
2. **Gọi `IngestionService.ingest(cid)`:**
   - Chuyển trạng thái `PENDING` $\rightarrow$ `TEXT_EXTRACTED` (sau khi lưu `.json` và `.txt` lên MinIO) $\rightarrow$ `INDEXED` (sau khi lưu vectors vào `document_chunks`).
3. **Hàm `_refresh_workspace_readiness(cid)` ([`L204-L310`](file:///c:/Users/ngant/DATN_N6/backend/app/workers/tasks/ingest_document.py#L204-L310)):**
   - Truy vấn mọi `workspace_id` có `SourceDocument` trỏ tới `content_id` vừa xử lý xong.
   - Gọi `get_workspace_document_counts(session, ws_id)` để đếm chính xác 4 con số từ DB:
     - `total`: Tổng số `SourceDocument` của Workspace.
     - `indexed`: Số tài liệu có `DocumentContent.status == INDEXED`.
     - `failed`: Số tài liệu có `DocumentContent.status == FAILED`.
     - `pending`: `max(0, total - indexed - failed)` (bao gồm cả file đang `PENDING`, `TEXT_EXTRACTED`, hoặc chưa tải được `content_id is None`).
   - **3 nhánh quyết định trạng thái:**
     - **Nhánh 1 (`pending > 0`):** Cập nhật tiến độ `"Đang xử lý tài liệu ({indexed + failed}/{total})"` vào Redis và phát event `workspace_progress`.
     - **Nhánh 2 (`pending == 0` và `indexed > 0`):** Chuyển `ws.status = WorkspaceStatus.READY`, phát event `workspace_ready` kèm cờ `has_failures = (failed > 0)`. Nếu có file lỗi, đính kèm cảnh báo `"Hoàn tất {indexed}/{total} tài liệu ({failed} tài liệu lỗi cần kiểm tra)."`.
     - **Nhánh 3 (`pending == 0` và `indexed == 0` và `failed > 0`):** Giữ `ws.status = WorkspaceStatus.CREATED`, phát event `workspace_failed` với thông báo `"Không thể xử lý tài liệu ({failed}/{total} tệp gặp lỗi)..."`.

---

### 3.2. Hạng mục 2: Cơ chế Báo lại Tiến trình & Trạng thái từ Worker (Redis + SSE + REST)

Hoàng đã xây dựng tầng giao tiếp 2 chiều hoàn chỉnh qua 3 file:
1. **Hạ tầng Redis State & Pub/Sub ([`backend/app/infrastructure/redis.py`](file:///c:/Users/ngant/DATN_N6/backend/app/infrastructure/redis.py#L23-L155)):**
   - **Kênh Pub/Sub:** `WORKSPACE_EVENTS_CHANNEL = "credit:workspace_events"`.
   - **Hàm phát sự kiện:** `publish_workspace_event(event)` serialize JSON và publish lên kênh.
   - **Hàm lắng nghe sự kiện:** `subscribe_workspace_events(poll_timeout=15.0)` mở Redis Pub/Sub generator; nếu sau 15 giây không có sự kiện nào thì `yield None` để Controller gửi frame `: keep-alive\n\n` giữ kết nối HTTP không bị proxy/browser ngắt.
   - **Bộ nhớ trạng thái tạm thời (TTL 24h):**
     - `set_workspace_sync_state` / `get_workspace_sync_state` (`credit:ws_sync:{workspace_id}`): Lưu `step` hiện tại và `error_message` tổng thể của Workspace.
     - `set_document_error` / `clear_document_error` / `get_document_errors` (`credit:doc_error:{doc_or_content_id}`): Dùng `MGET` đọc hàng loạt lỗi của từng tài liệu trong 1 round-trip Redis duy nhất.
2. **SSE Endpoint cho Admin ([`credit_controller.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/credit/controllers/credit_controller.py#L51-L76)):**
   - `GET /api/v1/credit/applications/events` (bảo vệ bởi `_admin: User = Depends(require_admin)`).
   - Ngay khi kết nối, trả frame đầu tiên `data: {"type": "connected"}\n\n`, sau đó stream toàn bộ sự kiện từ `subscribe_workspace_events` và tự động thoát vòng lặp khi `await request.is_disconnected()`.
3. **Bổ sung thống kê tài liệu vào REST API ([`credit_service.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/credit/services/credit_service.py#L37-L195) & [`dtos/credit.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/credit/dtos/credit.py#L39-L81)):**
   - Mở rộng `CreditApplicationListItemOut` và `CreditApplicationDetailOut` thêm 6 trường tiến độ:
     - `total_documents`, `indexed_documents`, `failed_documents`, `pending_documents`
     - `processing_step`, `processing_error`
   - Trong `CreditApplicationDetailOut`, trả thêm mảng `documents: list[ApplicationDocumentOut]`, mỗi phần tử gồm `doc_id`, `content_id`, `doc_title`, `document_type`, `source_url`, `status`, `page_count`, `error_message`, `synced_at`.
   - Hàm `_build_app_document_stats` kết hợp trạng thái `DocumentContent` từ PostgreSQL với `err_map` từ Redis: ngay cả khi tài liệu bị lỗi ở bước tải DMS (`content_id = None`, chưa có bản ghi `DocumentContent`), nếu Redis có `doc_err` cho `doc_id` thì hàm vẫn suy luận chính xác `status = DocumentProcessingStatus.FAILED` và gắn `error_message` vào tài liệu đó.

---

### 3.3. Hạng mục 3: Hiển thị Tiến trình trên Admin Portal (`frontend/admin-app`)

1. **Client SSE tự động kết nối & Reconnect ([`applicationsService.ts`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/services/applicationsService.ts#L183-L247)):**
   - Hàm `subscribeApplicationEvents(onEvent)` dùng `fetch('/api/v1/credit/applications/events')` với header `Authorization: Bearer ${token}` (vì `EventSource` mặc định của trình duyệt không truyền được Bearer token).
   - Đọc `ReadableStream` theo từng khối `\n\n`, parse JSON dòng `data: ` và gọi `onEvent`.
   - Nếu mất mạng hoặc server restart, tự động đặt `setTimeout(connect, 3000)` để kết nối lại sau 3 giây cho đến khi component unmount (`controller.abort()`).
2. **Cập nhật State Realtime tại Trang Danh Sách ([`pages/applications/index.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/pages/applications/index.tsx#L55-L113)):**
   - Khi nhận event SSE (`workspace_progress`, `workspace_ready`, `workspace_failed`), hàm `applyEventToItem` tìm đúng hồ sơ trong mảng `items` (và cả `selectedApp` nếu đang mở Modal chi tiết) để cập nhật tức thời các trường `workspace_status`, `total_documents`, `indexed_documents`, `failed_documents`, `pending_documents`, `processing_step`, `processing_error`.
   - Hiển thị banner thông báo tự động trên đầu trang khi hồ sơ chuyển sang `READY` hoặc báo lỗi đỏ khi `workspace_failed`.
3. **Hiển thị Badge trạng thái tại Bảng Hồ Sơ ([`ApplicationTable.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/applications/ApplicationTable.tsx#L103-L156)):**
   - Khi hồ sơ đang `IN_PROCESSING`:
     - Đang xử lý (`workspace_status === 'CREATED'`): Hiện pill vàng có chấm tròn nhấp nháy `WS: CREATED (x/y)` kèm tooltip bước xử lý hiện tại (`item.processing_step`).
     - Lỗi toàn bộ (`failed > 0 && pending === 0 && indexed === 0`): Hiện pill đỏ `WS: ERROR (failed/total)`.
     - Đã sẵn sàng (`workspace_status === 'READY'`): Hiện pill xanh `WS: READY (indexed/total)`. Nếu có lỗi một phần (`failed_documents > 0`), hiện thêm dòng cảnh báo vàng `⚠ N tệp lỗi` ngay bên dưới.
4. **Thanh ProgressBar, Danh sách Tài liệu & Nút Retry tại Modal Chi Tiết ([`ApplicationDetailView.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/applications/ApplicationDetailView.tsx#L86-L502)):**
   - **Đồng bộ ngầm (`silent refresh`):** Hook `useEffect` (dòng [`L137-L146`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/applications/ApplicationDetailView.tsx#L137-L146)) theo dõi các chỉ số từ `initialItem` (được cập nhật qua SSE từ trang cha) và tự động gọi `fetchDetail(true)` (không bật spinner loading che màn hình) để làm mới trạng thái từng file (`PENDING` $\rightarrow$ `EMBEDDING (N tr)` $\rightarrow$ `✓ INDEXED (N tr)` / `✕ FAILED`).
   - **Thanh tiến trình (`ProgressBar`):** Tính `progressPercent = Math.round(((indexedDocs + failedDocs) / totalDocs) * 100)`, đổi màu thông minh (Xanh `bg-brand` khi bình thường, Vàng `bg-amber-500` khi lỗi một phần, Đỏ `bg-red-500` khi lỗi 100%) kèm dòng chữ bước hiện tại (`currentStep`).

---

### 3.4. Hạng mục 4: Cơ chế Xử lý Lỗi & Phục hồi (Error Handling, Retry & Reaper)

Hoàng đã bao phủ đầy đủ các kịch bản lỗi nêu trong đặc tả:

1. **Lỗi ngay lúc đẩy Job ban đầu (`enqueue_job_payload` thất bại khi Redis/ARQ gặp sự cố):**
   - Tại [`WorkspaceService.create_workspace_for_application`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/workspace/services/workspace_service.py#L115-L145): Bọc `enqueue_job_payload` trong `try...except`. Nếu lỗi, không làm crash API tiếp nhận hồ sơ mà ghi trạng thái `"Tạm dừng xử lý"` kèm thông báo `"Hệ thống xử lý tài liệu đang bận hoặc gián đoạn kết nối. Vui lòng thử lại sau."` để Admin thấy cảnh báo và nhấn **Thử lại tất cả**.
2. **Phân loại lỗi Tạm thời vs. Vĩnh viễn trong `ingest_document` ([`ingest_document.py`](file:///c:/Users/ngant/DATN_N6/backend/app/workers/tasks/ingest_document.py#L108-L157)):**
   - **Lỗi Hủy / Timeout (`asyncio.CancelledError`, `OcrCancelledError`):** Xóa heartbeat, ghi lỗi `"Quá thời gian xử lý tài liệu. Vui lòng thử lại."`, đánh dấu `FAILED` trong DB session mới và cập nhật readiness của Workspace.
   - **Lỗi Engine OCR chưa sẵn sàng (`OcrEngineUnavailableError`) hoặc Lỗi bất ngờ (Mạng, MinIO, Embedding API):**
     - Nếu `job_try < MAX_TRIES` (3 lần): Ghi thông báo `"Tài liệu đang được tự động thử lại (lần {job_try}/3)."` và ném `raise Retry(defer=30 * job_try)` để ARQ tự động chạy lại sau 30s, 60s.
     - Nếu đã hết 3 lần: Đánh dấu `FAILED` và báo lỗi thân thiện cho Admin.
   - **Lỗi Vĩnh viễn (`UnsupportedDocumentError`, `NotFoundError` — file PDF hỏng, ảnh trống, định dạng không hỗ trợ):** Không retry vô ích; đánh dấu `FAILED` ngay ở lần chạy đầu tiên và trả về `0`.
3. **Cron Reaper dọn dẹp tài liệu bị kẹt (`reap_stuck_ingests` tại [`ingest_document.py`](file:///c:/Users/ngant/DATN_N6/backend/app/workers/tasks/ingest_document.py#L159-L180) & [`arq_worker.py`](file:///c:/Users/ngant/DATN_N6/backend/app/workers/arq_worker.py#L36-L38)):**
   - Đăng ký chạy định kỳ vào các phút `{2, 17, 32, 47}` mỗi giờ.
   - Tìm mọi `DocumentContent` đang ở trạng thái `PENDING` hoặc `TEXT_EXTRACTED` có `created_at` quá 180 giây.
   - Kiểm tra `_is_ingest_active(cid)`: nếu không còn heartbeat `credit:ingest_hb:{cid}` VÀ không còn nằm trong hàng đợi ARQ (`arq:job:ingest:{cid}`, `arq:in-progress:ingest:{cid}`), Reaper tự động đánh dấu `FAILED`, ghi lỗi `"Tiến trình xử lý bị gián đoạn. Vui lòng nhấn Thử lại."` và gọi `_refresh_workspace_readiness(cid)` để giải phóng Workspace khỏi trạng thái treo.
4. **API & Logic Retry từ phía Admin (`POST /api/v1/credit/applications/{application_id}/retry`):**
   - Triển khai tại [`credit_controller.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/credit/controllers/credit_controller.py#L125-L139) $\rightarrow$ [`credit_service.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/credit/services/credit_service.py#L225-L254) $\rightarrow$ [`workspace_service.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/workspace/services/workspace_service.py#L148-L261).
   - Hỗ trợ **2 chế độ chạy lại linh hoạt**:
     - **Chế độ 1 — Thử lại 1 tài liệu cụ thể (`body.doc_id != None`):**
       - Nếu tài liệu đã tải về MinIO (`source_doc.content_id != None`): Xóa lỗi Redis, đặt lại `DocumentContent.status = PENDING`, và đẩy trực tiếp `IngestDocumentPayload(content_id=..., force=True)` (không cần chạy lại `sync_dms`).
       - Nếu tài liệu bị lỗi từ bước tải DMS (`source_doc.content_id == None`): Tự động fallback sang chạy `SyncDmsPayload(..., force=True)` để tải lại từ DMS.
     - **Chế độ 2 — Thử lại / Đồng bộ lại toàn bộ hồ sơ (`body.doc_id == None`):**
       - Đặt lại toàn bộ `DocumentContent` đang `FAILED` của hồ sơ về `PENDING`, xóa lỗi Redis, phát sự kiện SSE `workspace_progress` (`"Đang đồng bộ và xử lý lại tài liệu..."`), và đẩy `SyncDmsPayload(..., force=True)`.
   - **Kỹ thuật `force=True` trong [`schemas.py`](file:///c:/Users/ngant/DATN_N6/backend/app/workers/schemas.py#L43-L66):**
     - Bình thường `build_job_id()` trả về `"ingest:{content_id}"` hoặc `"sync_dms:{workspace_id}"` để chống enqueue trùng. Nhưng vì ARQ giữ kết quả job (`keep_result = 3600` giây), nếu dùng lại `job_id` cố định ngay sau khi job vừa chạy xong thì ARQ sẽ từ chối enqueue. Do đó Hoàng đã thiết kế: khi `force=True`, `build_job_id()` trả về `None` để ARQ sinh UUID mới và cho phép thực thi lại ngay lập tức!

---

## 4. Kiểm Tra Tuân Thủ Quy Tắc Dự Án (`AGENTS.md` & `task-w7-hoang.md`)

1. **Tuân thủ Ranh giới Phân hệ (Architectural Boundaries):**
   - **ĐẠT 100%.** Qua kiểm tra `git show --stat` trên các commits Tuần 7 (`f6bb98a`, `e022a01`, `f3a53de`), Hoàng **hoàn toàn không chạm vào bất kỳ file nào trong `frontend/user-app`** hay các module `conversation` / `investigation` của nhánh Chuyên viên Thẩm định.
   - Các hàm đọc Workspace của Chuyên viên (`assert_access`, `list_for_user` trong [`workspace_service.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/workspace/services/workspace_service.py#L43-L61)) được giữ nguyên vẹn.
2. **Tuân thủ Bảo mật & Xác thực (Authentication & Authorization):**
   - **ĐẠT 100%.** Toàn bộ các endpoint dành cho Admin trong [`credit_controller.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/credit/controllers/credit_controller.py) (`/applications/events`, `/process`, `/retry`, `/close`, `/sync-los`) đều sử dụng chuẩn `Depends(require_admin)`. Không có bất kỳ hàm bypass auth hay dummy user nào.

---

## 5. Một Số Điểm Lưu Ý Nhỏ (Edge Cases Phát Hiện Qua Điều Tra)

Mặc dù toàn bộ luồng của Hoàng đã được thiết kế và cài đặt rất chỉn chu, qua quá trình đọc code chi tiết có **2 điểm nhỏ** bạn có thể lưu ý khi vận hành hoặc review với Hoàng:

1. **Hiệu năng Redis khi danh sách hồ sơ rất lớn (`CreditService.get_all_credit_application`):**
   - Trong [`credit_service.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/credit/services/credit_service.py#L112-L116), vòng lặp `for app, comp, ws, analyst in rows:` gọi `await self._build_app_document_stats(...)` cho từng hồ sơ (với `limit = 10` ở Frontend thì sẽ thực hiện tối đa 10 lệnh `GET` + 10 lệnh `MGET` tới Redis cho mỗi lần tải trang). Với quy mô 10–20 hồ sơ/trang hiện tại thì tốc độ rất nhanh (~1-2ms), hoàn toàn không gây nghẽn.
2. **Nút "Thử lại" cho tài liệu lỗi tải DMS (`content_id = None`):**
   - Nếu một tài liệu bị lỗi ngay từ bước tải file vật lý từ DMS (`source_doc.content_id == None`), khi Admin bấm nút **"Thử lại"** trên dòng tài liệu đó (`handleRetry(doc.doc_id)`), [`WorkspaceService.retry_workspace_processing`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/workspace/services/workspace_service.py#L175-L198) thấy `source_doc.content_id is None` nên sẽ tự động rơi xuống nhánh dưới là **chạy lại `SyncDmsPayload(force=True)` cho cả hồ sơ**. Hành vi này là hoàn toàn đúng đắn vì chỉ có task `sync_dms` mới có logic gọi `gateway.dms.download` để tải lại file từ DMS.
