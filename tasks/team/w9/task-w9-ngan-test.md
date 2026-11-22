# Kế hoạch & Đặc tả Kiểm thử Tự động Tuần 9 (`pytest`) — Nhánh Chuyên viên Thẩm định (`dev/ngan`)

**Phân hệ phụ trách:** Xác thực & Phân quyền (`identity/auth`), Không gian Thẩm định Chuyên viên (`workspace` read-only & DMS Search), Quản lý Hội thoại, Đánh dấu & Đánh giá (`conversation`: Threads, Turns, SSE Stream, Cancel, Bookmarks, Feedbacks + Langfuse Score), Khung Điều tra Đa bước ReAct & 5 Công cụ (`investigation`: `AgentLoop`, Guardrail Trích dẫn Đa hình `DocumentChunk` XOR `ExternalQueryRecord`) & Tra cứu Trực tiếp Hệ thống Ngoài (`external_query`: CIC/T24 & Audit Log)  
**Người thực hiện:** Ngân (`dev/ngan`)  
**Căn cứ chiến lược & đặc tả:**
- [`note-local/plan/test-plan/test-strategy-and-current-status.md`](../../../note-local/plan/test-plan/test-strategy-and-current-status.md) *(Chiến lược Kiểm thử 3 Bước — Bước 2: Code Test Tự động bằng `pytest`)*
- [`tasks/team/w6/task-w6-ngan.md`](../w6/task-w6-ngan.md) *(Tuần 6: Auth JWT, Phân quyền Workspace Semi-Join, Threads & Turns)*
- [`tasks/team/w7/task-w7-ngan.md`](../w7/task-w7-ngan.md) *(Tuần 7: SharedPrefixPrompt, IntentGateService 3 nhánh, SSE Stream & Cancel Turn/Run)*
- [`tasks/team/w8/task-w8-ngan.md`](../w8/task-w8-ngan.md) *(Tuần 8: ReAct AgentLoop đa bước, 5 Core Tools, AST Calculator, Guardrail chống bịa trích dẫn đa hình XOR)*
- [`tasks/team/w9/task-w9-ngan-code.md`](./task-w9-ngan-code.md) *(Tuần 9: Hoàn thiện Backend & UI cho `UC-05a`, `UC-05b`, `UC-07`, `UC-08`, `UC-09`, `UC-10`)*

---

## 1. Mục tiêu & Hiện trạng Kiểm thử Nhánh `dev/ngan`

### 1.1. Những hạng mục Test đã hoàn thiện ở Tuần 6 – Tuần 8 (Cần duy trì 100% PASS)
Trong các tuần 6–8, nhánh `dev/ngan` đã xây dựng nền tảng test rất vững chắc cho các phần đã code xong:
- **Unit Tests (`backend/tests/unit/`):**
  - `test_core.py`: Băm mật khẩu `bcrypt`, phát hành/giải mã JWT, khóa tài khoản `is_active=False`, đồng bộ Enum với `schema.sql`.
  - `test_conversation.py`: Phân loại `IntentGateService` (`INVESTIGATE`, `CHITCHAT`, `OUT_OF_SCOPE`, fail-open khi `logprobs` thấp) và xử lý ngắt kết nối SSE sớm.
  - `test_investigation_step0.py`: Khớp tuyệt đối `SharedPrefixPrompt` giữa Call 1 và Call 2, đồng bộ trạng thái `InteractionTurn` $\leftrightarrow$ `InvestigationRun` khi hoàn tất, khi hủy (`USER_ABORTED`) và khi lỗi (`SYSTEM_CRASH`).
  - `test_agent_loop_phase1.py`: 14 bài test chuyên sâu bảo vệ 5 công cụ điều tra (`list_documents`, `search_documents` với Accounting Query Expansion & Hybrid Rescue, `query_cic`, `query_t24`, `calculate` AST), Guardrail lọc 100% trích dẫn bịa đặt (`chunk_id` XOR `external_query_record_id`), và cơ chế `Force Final Synthesis` khi chạm trần số bước.
- **Integration Tests (`backend/tests/integration/test_api.py`):**
  - Đã bao phủ đăng nhập, đổi mật khẩu, chặn token khi khóa user, phân quyền Workspace (`ASSIGNED` vs `REVOKED` vs `CLOSED`), Semi-Join chống nhân bản Workspace, tạo Thread/Turn và stream SSE 3 nhánh ở mức Bước 0.

### 1.2. Trọng tâm Công việc Kiểm thử Tuần 9 (`pytest`)
Vì các tính năng trong [`task-w9-ngan-code.md`](./task-w9-ngan-code.md) (`UC-05a`, `UC-05b`, `UC-07`, `UC-08`, `UC-09`, `UC-10`) đang được phát triển trong Tuần 9 và file E2E [`backend/tests/e2e/test_qa_flow.py`](../../../backend/tests/e2e/test_qa_flow.py) hiện vẫn đang để `@pytest.mark.skip(reason="chờ cài đặt agent")`, nhiệm vụ test bằng code của Ngân trong Tuần 9 gồm **3 hạng mục cốt lõi**:
1. **Unit Tests cho các nghiệp vụ Chuyên viên Tuần 9 (`backend/tests/unit/test_w9_analyst_features.py`):** Kiểm thử logic làm giàu dữ liệu bằng chứng/trích dẫn đa hình (`EnrichedEvidenceOut`, `EnrichedCitationOut`), ràng buộc đánh giá `Feedback` (`BAD` bắt buộc có `reasons`) + đồng bộ điểm lên Langfuse, logic Upsert Bookmark, tìm kiếm tài liệu DMS cấp Workspace và cảnh báo lệch mã số thuế/CIF khi tra cứu trực tiếp CIC/T24.
2. **Integration Tests trên PostgreSQL thật cho các API Tuần 9 (`backend/tests/integration/test_w9_analyst_api.py` hoặc mở rộng `test_api.py`):** Kiểm thử toàn bộ các REST endpoint mới của `UC-05a`, `UC-05b`, `UC-07`, `UC-08`, `UC-09`, `UC-10` kèm kiểm tra chống IDOR, phân quyền Workspace và tính bất biến của nhật ký `external_query_records`.
3. **Hoàn thiện Backend API E2E Test (`backend/tests/e2e/test_qa_flow.py`):** Bỏ `@pytest.mark.skip`, dùng `pytest` + `httpx.AsyncClient` + `FakeLLMGateway` nối thông toàn bộ luồng Hỏi đáp ReAct đa bước $\rightarrow$ Gọi 5 công cụ $\rightarrow$ Lưu DB $\rightarrow$ Trả về câu trả lời kèm `evidences` & `citations` đa hình (`bbox`, `page_number`, bản ghi CIC/T24) $\rightarrow$ Chuyên viên bấm xem nguồn trích dẫn, lưu Bookmark và gửi Feedback.

---

## 2. Ranh giới Phân công Kiểm thử (Scope & Boundaries)

### 2.1. Phạm vi của Ngân (In-Scope)
- **Các module Backend cần được kiểm thử:**
  - `backend/app/modules/identity/` *(Phần Auth: `auth_controller.py`, `auth_service.py`, `app/api/deps.py`)*.
  - `backend/app/modules/conversation/` *(Toàn bộ Threads, Turns, SSE Stream, Cancel, Bookmarks, Feedbacks)*.
  - `backend/app/modules/investigation/` *(Toàn bộ ReAct `AgentLoop`, 5 Tools, Output Parser & Guardrail, và hàm làm giàu `enrich_evidences_for_runs`)*.
  - `backend/app/modules/external_query/` *(Toàn bộ tra cứu trực tiếp CIC/T24 cho Chuyên viên, cảnh báo lệch MST/CIF và ghi `ExternalQueryRecord`)*.
  - `backend/app/modules/workspace/` *(Các API Read-only dành cho Chuyên viên: `GET /workspaces`, `GET /workspaces/{id}`, và bộ 4 API tra cứu tài liệu DMS trong Workspace `GET /workspaces/{id}/documents*`)*.
- **Các file Test Ngân phụ trách tạo mới / hoàn thiện:**
  1. `backend/tests/unit/test_w9_analyst_features.py` *(Tạo mới — Unit test cho toàn bộ logic nghiệp vụ Tuần 9)*.
  2. `backend/tests/integration/test_api.py` *(Mở rộng hoặc tách file `backend/tests/integration/test_w9_analyst_api.py` — Integration test trên DB thật cho các endpoint UC-05a, UC-05b, UC-07, UC-08, UC-09, UC-10)*.
  3. `backend/tests/e2e/test_qa_flow.py` *(Hoàn thiện — Bỏ `@pytest.mark.skip`, viết trọn vẹn luồng E2E Hỏi đáp AI ReAct đa bước & Trích dẫn nguồn)*.

### 2.2. Ngoài phạm vi của Ngân (Out-of-Scope — Phần của Hoàng)
- Không can thiệp vào các bài test thuộc phân hệ Admin User CRUD (`/api/v1/users`), Admin Credit Applications (`/api/v1/credit/applications`), ARQ Worker (`sync_dms`, `ingest_document`) hay Admin Knowledge CRUD (`/api/v1/knowledge`).
- Không viết code test cho giao diện React (`frontend/user-app`, `frontend/admin-app`).

---

## 3. Đặc tả Chi tiết Các Hạng mục Test Cần Viết

### 3.1. Nhóm 1 — Unit Tests: Nghiệp vụ Chuyên viên Tuần 9 (`UC-05a`, `UC-05b`, `UC-07`, `UC-08`, `UC-09`, `UC-10`)
- **File mục tiêu:** `backend/tests/unit/test_w9_analyst_features.py` *(Tạo mới theo đúng mục 5.1.13 của `task-w9-ngan-code.md`)*
- **Các kịch bản (Test Cases) bắt buộc triển khai:**
  1. **Làm giàu Bằng chứng & Trích dẫn Đa hình trên `TurnOut` (`UC-07` — `enrich_evidences_for_runs`):**
     - **Trích dẫn Tài liệu (`source_type == "DOCUMENT_CHUNK"`):** Kiểm chứng hàm làm giàu nối đúng từ `CitationReference.document_chunk_id` sang `DocumentChunk` $\rightarrow$ `DocumentContent` $\rightarrow$ `SourceDocument` (phạm vi `"WORKSPACE"`) hoặc `KnowledgeDocumentVersion` (phạm vi `"KNOWLEDGE"`), trả về đầy đủ `doc_title`, `document_type`, `page_number`, `paragraph_index`, `bounding_boxes`, `chunk_text` và `quote_snippet`.
     - **Trích dẫn Hệ thống Ngoài (`source_type == "EXTERNAL_RECORD"`):** Kiểm chứng hàm làm giàu nối đúng từ `CitationReference.external_query_record_id` sang `ExternalQueryRecord` $\rightarrow$ `ExternalSourceSystem`, trả về đầy đủ `system_code` (`"CIC"` | `"T24"`), `lookup_key`, `queried_at`, `response_status`, `quote_snippet`.
     - **Nạp Batch chống N+1 Query:** Khi một Thread có nhiều `InteractionTurn`, hàm nạp batch `evidences`, `bookmark` và `feedback` của `current_user` cho toàn bộ danh sách turns một cách chính xác.
  2. **Ràng buộc Đánh giá Câu trả lời & Đồng bộ Điểm Langfuse (`UC-09` — `upsert_feedback`):**
     - **Đánh giá `BAD` thiếu mã lỗi (`reasons = []`):** Gọi `ConversationService.upsert_feedback` với `rating = RatingEnum.BAD` và `reasons = []` $\rightarrow$ Bắt buộc ném `BadRequestError` (*"Khi đánh giá chưa tốt (BAD), vui lòng chọn ít nhất một mã nguyên nhân lỗi"*).
     - **Đánh giá `BAD` hợp lệ ($\ge 1$ mã trong 10 mã `FeedbackReason`):** Lưu thành công danh sách mã lỗi (ví dụ `[FeedbackReason.WRONG_CITATION, FeedbackReason.CALCULATION_ERROR]`) + `comment`, đồng thời gọi `telemetry.score(trace_id=str(turn_id), name="analyst_feedback", value=0.0, ...)`.
     - **Đánh giá `GOOD`:** Cho phép `reasons = []`, lưu thành công và gọi `telemetry.score(..., value=1.0)`.
     - **Cơ chế Upsert (`UNIQUE(user_id, turn_id)`):** Khi chuyên viên đổi đánh giá từ `GOOD` sang `BAD` (hoặc ngược lại) trên cùng một `turn_id`, hệ thống cập nhật trực tiếp bản ghi `Feedback` hiện có thay vì tạo bản ghi trùng.
  3. **Quản lý Đánh dấu (`UC-08` — `upsert_bookmark`, `delete_bookmark`) & Hội thoại (`UC-10` — `update_thread`, `delete_thread`):**
     - Kiểm chứng `upsert_bookmark`: Lần gọi đầu tiên tạo mới `Bookmark`; lần gọi thứ hai trên cùng `(user_id, turn_id)` cập nhật lại trường `note`.
     - Kiểm chứng chống IDOR: Nếu truyền `turn_id` không thuộc `thread_id` hoặc `thread_id` không thuộc `workspace_id`, dịch vụ ném `NotFoundError` ngay lập tức.
  4. **Tra cứu Trực tiếp CIC & T24 kèm Cờ Cảnh báo Lệch Định danh (`UC-05a` — `ExternalQueryService`):**
     - **Khớp định danh (`identity_mismatch_warning == False`):** Khi chuyên viên tra cứu CIC với `tax_code` trùng khớp với `company.tax_code` của hồ sơ vay trong Workspace (hoặc bỏ trống để lấy mặc định từ hồ sơ) $\rightarrow$ `identity_mismatch_warning = False`, `warning_message = None`.
     - **Lệch định danh (`identity_mismatch_warning == True`):** Khi chuyên viên nhập một `tax_code` (CIC) hoặc `cif_code` (T24) khác với doanh nghiệp của Workspace hiện tại $\rightarrow$ hệ thống vẫn trả kết quả tham khảo nhưng **bắt buộc bật cờ `identity_mismatch_warning = True` kèm `warning_message` cảnh báo rõ ràng**.
     - **Ràng buộc khoảng ngày T24 (`ck_eqr_date_range`):** Nếu truyền `end_date < start_date` khi tra cứu T24 $\rightarrow$ ném `BadRequestError` trước khi gọi xuống gateway.
     - **Luôn ghi vết Kiểm toán (`ExternalQueryRecord`):** Mọi lượt tra cứu trực tiếp của chuyên viên (dù `SUCCESS` hay `NOT_FOUND`) đều tạo bản ghi trong `external_query_records` với `user_id = current_user.user_id` và `run_id = None`.

---

### 3.2. Nhóm 2 — Integration Tests: Kiểm thử Toàn diện Các REST API Chuyên viên trên PostgreSQL Thật
- **File mục tiêu:** Mở rộng `backend/tests/integration/test_api.py` hoặc tạo mới `backend/tests/integration/test_w9_analyst_api.py`
- **Các kịch bản (Test Cases) bắt buộc triển khai trên DB thật:**
  1. **API Quản lý Bookmark & Feedback trên Turn (`UC-08` & `UC-09`):**
     - `PUT /api/v1/workspaces/{ws_id}/threads/{tid}/turns/{turn_id}/bookmark`: Tạo mới bookmark (`note="Cần lưu ý khoản vay Techcombank"`), gọi `PUT` lần 2 để sửa `note` (kiểm chứng trong DB vẫn chỉ có đúng 1 dòng `Bookmark` cho cặp `(user_id, turn_id)`).
     - `GET /api/v1/workspaces/{ws_id}/threads/{tid}`: Kiểm chứng trường `turns[i].bookmark` trả về đúng bookmark của chuyên viên đang đăng nhập (`a1`), không bị lẫn với bookmark của chuyên viên khác.
     - `DELETE .../bookmark` (`204 No Content`): Xóa bookmark thành công.
     - `PUT /api/v1/workspaces/{ws_id}/threads/{tid}/turns/{turn_id}/feedback`:
       - Gửi `{"rating": "BAD", "reasons": []}` $\rightarrow$ nhận `400 Bad Request`.
       - Gửi `{"rating": "BAD", "reasons": ["WRONG_CITATION", "HALLUCINATED_EVIDENCE"], "comment": "Sai số trang"}` $\rightarrow$ nhận `200 OK`, kiểm chứng mảng enum `reasons` được lưu đúng vào PostgreSQL và hiển thị trên `turns[i].feedback`.
       - Gửi `{"rating": "GOOD", "reasons": []}` $\rightarrow$ cập nhật (upsert) thành công sang `GOOD`.
       - `DELETE .../feedback` (`204 No Content`): Rút lại đánh giá thành công.
  2. **API Đổi tên & Xóa Cuộc trò chuyện (`UC-10`):**
     - `PATCH /api/v1/workspaces/{ws_id}/threads/{tid}` với `{"title": "Đối chiếu BCTC & CIC Thép Hoà Bình"}` $\rightarrow$ đổi tên thành công (`200 OK`) và trigger cập nhật `updated_at`.
     - `DELETE /api/v1/workspaces/{ws_id}/threads/{tid}` (`204 No Content`) $\rightarrow$ xóa Thread và kiểm chứng `GET` lại trả về `404 Not Found`.
  3. **API Tra cứu Tài liệu DMS, Xem Chunk & Cô lập Phạm vi Workspace (`UC-05b` & `UC-07`):**
     - Seed 2 Workspace (`ws_1` của `analyst_1` có tài liệu `content_1`, và `ws_2` có tài liệu `content_2`) cùng 1 văn bản Quy định nội bộ đang hiệu lực (`content_kb`).
     - `GET /api/v1/workspaces/{ws_1}/documents`: Trả về đúng tài liệu thuộc `ws_1` và tài liệu `Knowledge Base` đang hiệu lực; **tuyệt đối không lộ** `content_2` của `ws_2`.
     - `GET /api/v1/workspaces/{ws_1}/documents/search?q=...&scope=all`: Tìm kiếm hybrid/keyword chỉ trả về các `DocumentChunk` thuộc `ws_1` và `Knowledge Base`.
     - `GET /api/v1/workspaces/{ws_1}/documents/{content_id}/chunks`:
       - Với `content_1` (thuộc `ws_1`) hoặc `content_kb` (thuộc Knowledge Base): Trả về `200 OK` kèm danh sách toàn bộ chunks sắp xếp theo `page_number ASC, paragraph_index ASC` và `bounding_boxes`.
       - **Chốt chặn bảo mật chống truy cập chéo (Anti-IDOR):** Khi `analyst_1` đứng ở `ws_1` nhưng truyền `content_2` (tài liệu của `ws_2`) vào `/workspaces/{ws_1}/documents/{content_2}/chunks` hoặc `/file` $\rightarrow$ Bắt buộc bị chặn với `403 Forbidden` hoặc `404 Not Found`!
  4. **API Tra cứu Trực tiếp Hệ thống Ngoài CIC / T24 & Nhật ký Kiểm toán (`UC-05a` & `UC-07`):**
     - `GET /api/v1/workspaces/{ws_id}/external-queries/context`: Trả về đúng thông tin định danh LOS của doanh nghiệp trong Workspace (`company_name`, `tax_code`, `cif_code`, `requested_amount`).
     - `POST /api/v1/workspaces/{ws_id}/external-queries/cic`:
       - Gọi với `tax_code` khớp hồ sơ $\rightarrow$ `200 OK`, `identity_mismatch_warning == False`, tạo 1 bản ghi trong bảng `external_query_records` (`user_id = a1.user_id`, `run_id = None`).
       - Gọi với `tax_code` khác hồ sơ $\rightarrow$ `200 OK`, `identity_mismatch_warning == True`, có `warning_message` cảnh báo lệch MST, và vẫn ghi nhận vào `external_query_records`.
     - `POST /api/v1/workspaces/{ws_id}/external-queries/t24`:
       - Kiểm chứng tổng hợp số liệu tài khoản/giao dịch T24 và ghi bản ghi kiểm toán `T24` vào `external_query_records`.
     - `GET /api/v1/workspaces/{ws_id}/external-queries` & `GET .../{record_id}`:
       - Liệt kê lịch sử truy vấn nguồn ngoài của Workspace (phân biệt rõ bản ghi do `user_id` hay `run_id` tạo).
       - Kiểm tra chống IDOR: Truyền `record_id` thuộc Workspace khác phải bị từ chối `404 Not Found`.

---

### 3.3. Nhóm 3 — Backend API E2E Test: Luồng Hỏi đáp ReAct Đa bước & Đối chiếu Trích dẫn Toàn trình
- **File mục tiêu:** `backend/tests/e2e/test_qa_flow.py` *(Bỏ `@pytest.mark.skip`, triển khai đầy đủ theo Chiến lược Test mục 2.2.C)*
- **Kịch bản E2E hoàn chỉnh (`test_e2e_react_investigation_with_polymorphic_citations_and_analyst_actions`):**
  1. **Bước 1 (Thiết lập Hồ sơ, Tài liệu & Chunks trong Workspace):**
     - Khởi tạo hồ sơ vay cho doanh nghiệp (VD: *Công ty Cổ phần Thép Hoà Bình*, `tax_code="0101234567"`, `cif_code="CIF000001"`), tạo `Workspace (status=READY)`, phân công cho chuyên viên `analyst_1`.
     - Nạp `SourceDocument` (BCTC 2025) + `KnowledgeDocumentVersion` (Quy định tín dụng nội bộ) kèm các `DocumentChunk` có tọa độ `bounding_boxes` và `page_number`.
  2. **Bước 2 (Chuyên viên đặt câu hỏi thẩm định qua SSE `/turns/stream` với `FakeLLMGateway` đa bước):**
     - Cấu hình `FakeLLMGateway` kịch bản 4 lượt gọi chuẩn xác:
       - *Call 1 (`IntentGate`):* Trả nhãn `"INVESTIGATE"`.
       - *Call 2 (`AgentLoop` Step 0):* LLM trả về `tool_calls` gọi đồng thời `search_documents` và `query_cic` (hoặc `query_t24`).
       - *Call 3 (`AgentLoop` Step 1):* Sau khi nhận kết quả chunk BCTC và bản ghi CIC thực tế từ DB/MockGateway, LLM gọi tiếp `calculate` để tính tỷ lệ tài chính.
       - *Call 4 (`AgentLoop` Step 2 - Kết luận):* LLM xuất JSON kết luận chứa:
         - 1 trích dẫn `chunk_id` thật (lấy từ `search_documents`),
         - 1 trích dẫn `external_query_record_id` thật (hoặc alias `"CIC"` từ `query_cic`),
         - **và cố tình chèn thêm 1 `chunk_id` giả (`00000000-0000-0000-0000-000000000000`)** để kiểm chứng Guardrail chống ảo giác ở mức E2E!
  3. **Bước 3 (Kiểm chứng Luồng SSE & Dữ liệu Lưu trữ trong PostgreSQL):**
     - Gọi `POST /api/v1/workspaces/{ws_id}/threads/{thread_id}/turns/stream`.
     - Kiểm chứng chuỗi sự kiện SSE nhận được có đầy đủ: `turn_started` $\rightarrow$ `intent_decided (INVESTIGATE)` $\rightarrow$ `run_started` $\rightarrow$ các sự kiện `step (phase="tool_execution")` cho từng tool $\rightarrow$ `token` $\rightarrow$ `final`.
     - Kiểm chứng payload `turn` trong sự kiện `final` (và khi gọi lại `GET /api/v1/workspaces/{ws_id}/threads/{thread_id}`):
       - `turn.status == "COMPLETED"`, `turn.termination_reason == "GOAL_REACHED"`, `turn.iteration_steps == 3`.
       - **Guardrail hoạt động hoàn hảo:** `chunk_id` giả đã bị lọc bỏ 100%; danh sách `turn.evidences` chỉ chứa đúng 2 trích dẫn hợp lệ:
         1. Trích dẫn `DOCUMENT_CHUNK`: có đầy đủ `doc_title`, `page_number`, `bounding_boxes`, `quote_snippet`.
         2. Trích dẫn `EXTERNAL_RECORD`: có đầy đủ `system_code == "CIC"`, `lookup_key == "0101234567"`, `external_query_record_id`.
  4. **Bước 4 (Chuyên viên bấm Kiểm tra Nguồn Trích dẫn, Lưu Bookmark & Đánh giá Feedback — Khép kín UC-07, UC-08, UC-09):**
     - Lấy `content_id` từ trích dẫn tài liệu trên `turn.evidences` $\rightarrow$ gọi `GET /api/v1/workspaces/{ws_id}/documents/{content_id}/chunks` để mở trình xem tài liệu & highlight đúng trang.
     - Lấy `external_query_record_id` từ trích dẫn CIC trên `turn.evidences` $\rightarrow$ gọi `GET /api/v1/workspaces/{ws_id}/external-queries/{record_id}` để xem bản ghi kiểm toán CIC gốc.
     - Chuyên viên lưu Bookmark (`PUT .../bookmark`) và gửi đánh giá `GOOD` (`PUT .../feedback`) cho lượt hỏi đáp vừa xong $\rightarrow$ gọi lại `GET /api/v1/workspaces/{ws_id}/bookmarks` xác nhận mục đánh dấu đã xuất hiện đầy đủ.

---

## 4. Hướng dẫn Chạy Test & Tiêu chí Nghiệm thu (Acceptance Criteria)

1. **Lệnh chạy kiểm thử tại thư mục `backend/`:**
   ```bash
   # 1. Kiểm tra chất lượng mã nguồn & linter
   ruff check app tests

   # 2. Chạy toàn bộ Unit Tests (bao gồm test_w9_analyst_features.py mới)
   pytest tests/unit -v

   # 3. Chạy Integration Tests & E2E Tests trên PostgreSQL thật
   pytest tests/integration tests/e2e -v
   ```
2. **Tiêu chí hoàn thành (Definition of Done):**
   - File `backend/tests/e2e/test_qa_flow.py` không còn bị `@pytest.mark.skip` và chạy **PASS 100%**.
   - File `backend/tests/unit/test_w9_analyst_features.py` và các bài test tích hợp trong `backend/tests/integration/` bao phủ toàn bộ 6 Use Case của Tuần 9 (`UC-05a`, `UC-05b`, `UC-07`, `UC-08`, `UC-09`, `UC-10`) chạy **PASS 100%**.
   - Tuyệt đối không bypass xác thực (`Depends(require_workspace_access)`, `Depends(get_current_user)`).
   - `ruff check app tests` sạch lỗi (`All checks passed!`).
   - Kiểm tra `git status` trước khi commit: không có file rác và không chạm vào các file thuộc phạm vi của nhánh `dev/hoang`.
