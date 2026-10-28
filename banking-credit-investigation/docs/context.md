# BỐI CẢNH VÀ ĐẶC TẢ NGHIỆP VỤ HỆ THỐNG (SYSTEM CONTEXT & SPECIFICATION)
> **Tài liệu chắt lọc phục vụ cài đặt code tối ưu**  
> *Nguồn trích xuất:* `Lấy yêu cầu, Phân tích và Thiết kế_N6.docx`  
> *CSDL tham chiếu:* `schema.sql` (PostgreSQL + pgvector)

---

## 1. TỔNG QUAN HỆ THỐNG & PHẠM VI (SYSTEM BOUNDARIES)

### 1.1. Mục đích
Hệ thống là **Trợ lý AI hỗ trợ thẩm định tín dụng doanh nghiệp**, giúp chuyên viên thẩm định (Credit Analyst) tự động hóa việc xác minh, đối chiếu thông tin từ hồ sơ vay (DMS), hệ thống lõi ngân hàng (T24), và Trung tâm Thông tin Tín dụng Quốc gia (CIC) kết hợp kho tri thức văn bản pháp lý/quy định nội bộ.

### 1.2. Nguyên tắc bất biến (Core Invariants & Boundaries)
- **Hỗ trợ, không thay thế con người:** Hệ thống KHÔNG tự động ra quyết định cấp tín dụng hay thay thế thẩm quyền phê duyệt của ngân hàng; KHÔNG tự động sinh toàn bộ báo cáo thẩm định cuối cùng.
- **Không tự suy diễn (Anti-Hallucination / Fact-grounded):** Mọi nhận định, câu trả lời bắt buộc phải có bằng chứng (`Evidence`) và trích dẫn (`Citation`) trỏ đến đoạn văn bản trong tài liệu (`DocumentChunk`) hoặc bản ghi hệ thống ngoài (`ExternalQueryRecord`). Nếu dữ liệu không đủ để kết luận, hệ thống phải trả lời rõ `"Không có căn cứ"` (`INSUFFICIENT_EVIDENCE`), tuyệt đối không bịa đặt.
- **Read-Only đối với hệ thống nguồn:** Tương tác với LOS, DMS, T24, CIC là **chỉ đọc (Read-only)**. Hệ thống không ghi đè, sửa đổi dữ liệu nguồn.
- **Cách ly dữ liệu theo Workspace:** Mỗi hồ sơ vay tương ứng duy nhất một `Workspace`. Chuyên viên chỉ được truy cập các workspace được phân công hợp lệ. Hồ sơ đã đóng (`CLOSED`) hoặc phân công bị thu hồi (`REVOKED`) thì lập tức chặn quyền truy cập.
- **Bắt buộc lưu vết kiểm toán (Fail-Closed Audit Trail):** Mọi thao tác truy vấn dữ liệu bên ngoài (do người dùng hay do AI Agent thực hiện) và cập nhật tri thức pháp lý đều phải ghi log vào CSDL (`external_query_records`). Nếu ghi log thất bại, giao dịch phải rollback / hủy hiển thị kết quả.

---

## 2. KIẾN TRÚC PHẦN MỀM & PHÂN TẦNG (SOFTWARE ARCHITECTURE)

Hệ thống tuân theo mô hình **Domain-Driven Design (DDD) / Clean Architecture** chia thành 5 tầng (Package):

```
┌──────────────────────────────────────────────────────────────┐
│ 1. View / Presentation Layer                                  │
│    - Admin UI (Quản trị hồ sơ, phân công, tri thức, audit)    │
│    - CreditAnalyst UI (Workspace, khung chat, tra cứu, trích dẫn)│
└──────────────────────────────┬───────────────────────────────┘
                               │ HTTP / WebSocket / gRPC
┌──────────────────────────────▼───────────────────────────────┐
│ 2. Application Layer (Services / Use Case Coordinators)       │
│    - AuthService               - WorkspaceService            │
│    - CreditService             - InvestigationService (Agent) │
│    - KnowledgeService          - ExternalQueryService        │
└──────────────────────────────┬───────────────────────────────┘
                               │
┌──────────────────────────────▼───────────────────────────────┐
│ 3. Domain Layer (Pure Business Entities & Domain Logic)      │
│    - Identity (User, UserRole)                                │
│    - Credit (Company, CreditApplication, Workspace, Assignment)│
│    - Knowledge (Category, Document, DocumentVersion, Content) │
│    - ExternalQuery (ExternalSourceSystem, ExternalQueryRecord)│
│    - Investigation (Thread, Turn, Run, Evidence, Citation)   │
└──────────────────────────────┬───────────────────────────────┘
                               │
┌──────────────────────────────▼───────────────────────────────┐
│ 4. Infrastructure Layer (Adapters, IO & External Comms)      │
│    - Repositories (PostgreSQL + pgvector via SQLAlchemy/Prisma)│
│    - Storage: MinIO (Raw files, OCR text JSON)               │
│    - Document Processing Pipeline (OCR Service, Chunking, Emb)│
│    - AI Agent Core (LLM orchestration: Qwen/DeepSeek/OpenAI,  │
│      Tool Execution Engine, ReAct loop, Prompt Manager)      │
│    - Tracing / Observability: Langfuse (Self-hosted container)│
│    - External Gateways: Mock/REST clients to CIC, T24, DMS, LOS│
└──────────────────────────────┬───────────────────────────────┘
                               │
┌──────────────────────────────▼───────────────────────────────┐
│ 5. External Systems (Hệ thống nguồn bên ngoài)               │
│    - LOS (Loan Origination System - Hồ sơ vay mới)           │
│    - DMS (Document Management System - File hồ sơ, BCTC, GPKD)│
│    - T24 (Core Banking - Dư nợ nội bộ, tài khoản, sao kê)    │
│    - CIC (Credit Information Center - Lịch sử nợ, nhóm nợ)   │
└──────────────────────────────────────────────────────────────┘
```

---

## 3. MA TRẬN PHÂN QUYỀN (RBAC) & KIỂM SOÁT WORKSPACE

| Chức năng | Admin | Analyst (Được gán) | Analyst (Chưa gán / Hồ sơ đóng) |
|---|:---:|:---:|:---:|
| Đăng nhập hệ thống (UC-00) | ✅ | ✅ | ✅ |
| Xem danh sách hồ sơ từ LOS, Tạo Workspace, Đóng hồ sơ (UC-01) | ✅ | ❌ | ❌ |
| Phân công / Hủy phân công chuyên viên vào Workspace (UC-02) | ✅ | ❌ | ❌ |
| Quản lý Kho tri thức: Thêm, sửa version, deactive văn bản (UC-03) | ✅ | ❌ | ❌ |
| Xem toàn bộ nhật ký truy vấn hệ thống ngoài - Audit Logs (UC-04) | ✅ | ❌ | ❌ |
| Xem Workspace được phân công, quản lý Thread hội thoại (UC-10) | ❌ | ✅ | ❌ (Chặn 403) |
| Gửi câu hỏi thẩm định cho AI Agent (UC-06) | ❌ | ✅ | ❌ (Chặn 403) |
| Xem trích dẫn bằng chứng, mở file gốc highlight (UC-07) | ❌ | ✅ | ❌ (Chặn 403) |
| Lưu / Bỏ lưu Bookmark câu hỏi đáp (UC-08) | ❌ | ✅ | ❌ (Chặn 403) |
| Gửi Feedback đánh giá câu trả lời (UC-09) | ❌ | ✅ | ❌ (Chặn 403) |
| Tra cứu trực tiếp CIC, T24, DMS (UC-05a, UC-05b) | ❌ | ✅ (Gắn workspace_id) | ❌ (Chặn 403) |

**Nguyên tắc triển khai:**
- Mỗi API liên quan đến thẩm định đều bắt buộc truyền `workspace_id`.
- Middleware kiểm tra: `workspace.status != 'CLOSED'` VÀ tồn tại `workspace_assignments` có `analyst_id == current_user.id` và `status == 'ASSIGNED'`. Nếu vi phạm trả về `403 Forbidden`.

---

## 4. MÁY TRẠNG THÁI & VÒNG ĐỜI NGHIỆP VỤ (STATE MACHINES)

### 4.1. Vòng đời Lượt tương tác (`InteractionTurn`)
Mỗi lần người dùng gửi một tin nhắn hỏi trong một `ConversationThread`:
```
[User gửi query]
       │
       ▼
    RECEIVED
       │
       ▼
SCOPE_CHECKING ──(Không thuộc nghiệp vụ tín dụng / rỗng)──► OUT_OF_SCOPE ──► COMPLETED
       │ (Hợp lệ)                                                              ▲
       ▼                                                                       │
 INVESTIGATING (Khởi tạo InvestigationRun)                                    │
       │                                                                       │
       ▼                                                                       │
SYNTHESIZING_RESPONSE ─────────────────────────────────────────────────────────┘
       │
       └──(Lỗi hệ thống nghiêm trọng / Crash)──► FAILED
```
- **Enum `turn_status`:** `RECEIVED` → `PROCESSING` (bao gồm Scope Checking & Investigating) → `COMPLETED` / `OUT_OF_SCOPE` / `FAILED`.

### 4.2. Vòng đời Lượt điều tra Agent (`InvestigationRun`)
Mỗi `InteractionTurn` hợp lệ sẽ kích hoạt 0..1 `InvestigationRun`:
```
  [Turn bắt đầu điều tra]
             │
             ▼
        INITIALIZED
             │
             ▼
 ┌──────► PLANNING ◄──────────────────────────────────────────────┐
 │           │                                                    │
 │           ├─► (Quyết định gọi Tool) ──► EXECUTING_TOOL ────────┘
 │           │                                                    
 │           ├─► (Vượt ngưỡng Max Steps: >= 8-10) ───────────────┐
 │           │                                                    │
 │           └─► (Đủ bằng chứng / Hết thông tin)                 │
 │                     │                                          │
 │                     ▼                                          │
 │                SYNTHESIZING                                    │
 │                     │                                          │
 │                     ▼                                          │
 │                 VERIFYING (Kiểm định trích dẫn & logic)        │
 │                     │                                          │
 │                     ├──(Chưa đạt & Còn retry) ─────────────────┘
 │                     │
 │                     ├──(Đạt yêu cầu) ──────────────────────────► COMPLETED (GOAL_REACHED)
 │                     │
 │                     └──(Hết retry / Không đủ bằng chứng) ──────► COMPLETED (INSUFFICIENT_EVIDENCE)
 │
 └──(Người dùng bấm dừng) ────────────────────────────────────────► CANCELED (USER_ABORTED)
 └──(Ngoại lệ sập/timeout/nguồn ngoài) ──────────────────────────► FAILED (TIMEOUT / EXTERNAL_SOURCE_ERROR)
```
- **Enum `run_status`:** `RUNNING`, `COMPLETED`, `FAILED`, `CANCELED`.
- **Enum `termination_reason`:** `GOAL_REACHED`, `MAX_STEPS_EXCEEDED`, `USER_ABORTED`, `TIMEOUT`, `EXTERNAL_SOURCE_ERROR`, `INSUFFICIENT_EVIDENCE`, `SYSTEM_CRASH`.

### 4.3. Pipeline xử lý tài liệu (`Document Ingestion Lifecycle`)
Áp dụng cho tài liệu hồ sơ vay (`source_documents`) và tài liệu quy định tri thức (`knowledge_document_versions`):
```
[Tải file lên MinIO]
       │
       ▼
    PENDING (Tính hash SHA-256, kiểm tra chống trùng file)
       │
       ▼
TEXT_EXTRACTED (OCR Service: bóc tách text, tọa độ bounding_boxes, page_number)
       │
       ▼
    INDEXED (Chunking 500-1000 tokens, embedding 1024-dim, lưu DocumentChunk vào pgvector)
       │
       └──(Bất kỳ bước nào gặp lỗi)──► FAILED
```
- **Enum `document_processing_status`:** `PENDING` → `TEXT_EXTRACTED` → `INDEXED` | `FAILED`.

---

## 5. CƠ CHẾ ĐIỀU TRA CỦA AI AGENT & ĐỊNH NGHĨA CÔNG CỤ (TOOLS)

### 5.1. Mô hình suy luận (ReAct / Plan-and-Solve)
Agent vận hành theo chu trình:
1. **Analyze & Plan:** Đọc câu hỏi, context lịch sử và hồ sơ doanh nghiệp hiện tại (`Company`, `CreditApplication`). Xác định thông tin cần xác minh.
2. **Execute Tools:** Gọi tuần tự hoặc song song các tool được cấp phép.
3. **Reason & Synthesize:** Tổng hợp bằng chứng (`Evidence`), đánh giá tính nhất quán giữa các tài liệu. Nếu phát hiện mâu thuẫn (VD: BCTC khai báo dư nợ 10 tỷ nhưng CIC báo cáo nợ 25 tỷ, hoặc có nợ nhóm 3), Agent tạo thêm truy vấn làm rõ.
4. **Verify Citations:** Kiểm tra lại tất cả các trích dẫn có trỏ đúng chunk tài liệu hoặc bản ghi external hay không trước khi trả câu lời cuối cùng.

### 5.2. Danh mục Công cụ cốt lõi (Tool Definitions)
Mỗi công cụ khi thực thi phải ghi nhận thông số vào bộ nhớ đệm lượt chạy:
1. `search_workspace_documents(workspace_id, query_text, doc_type=None, top_k=5)`:
   - Tìm kiếm kết hợp (Hybrid Search: Vector pgvector + Keyword/BM25) trên các `document_chunks` thuộc hồ sơ của workspace đó.
2. `search_knowledge_base(query_text, category_id=None, top_k=3)`:
   - Tra cứu quy định pháp lý, cẩm nang tín dụng, thông tư NHNN còn hiệu lực (`expiry_date IS NULL OR expiry_date >= current_date`).
3. `query_cic_credit_history(tax_code, start_date=None, end_date=None)`:
   - Tra cứu lịch sử nợ, nhóm nợ, TCTD đang có quan hệ qua mock CIC Gateway. Tự động ghi `external_query_records` (run_id = agent run).
4. `query_t24_account_summary(cif_code, tax_code)`:
   - Tra cứu số dư tài khoản, hạn mức hiện hữu, lịch sử giao dịch dòng tiền nội bộ qua T24 Gateway. Tự động ghi `external_query_records`.
5. `calculate_financial_metrics(expression, variables_json)`:
   - Công cụ tính toán chuyên dụng (Python math engine an toàn) để tính các chỉ số tài chính (D/E, CR, Quick Ratio, DSCR...). **NFR-004 cấm LLM tự tính nhẩm các phép tính số liệu phức tạp để tránh sai lệch**.

---

## 6. QUY CHUẨN BẰNG CHỨNG & TRÍCH DẪN (EVIDENCE & CITATION INTEGRITY)

Để giải quyết vấn đề truy vết và chống ảo giác (Hallucination), tầng code phải tuân thủ nghiêm ngặt quan hệ dữ liệu:

```
InvestigationRun (1)
       │
       ▼ (1..*)
    Evidence (Trích xuất thông tin, diễn giải, điểm tin cậy)
       │
       ▼ (1..*)
    Citation (quote_snippet: câu chữ thực tế được trích dẫn)
       │
       ▼ (1:1 Bắt buộc)
CitationReference
       ├── (Hoặc) document_chunk_id ────────► document_chunks (page_number, bounding_boxes, text)
       └── (Hoặc) external_query_record_id ──► external_query_records (raw JSON result từ CIC/T24)
```

**Quy tắc nghiệp vụ trên Code:**
- **Ràng buộc XOR trên CitationReference:** Đúng 1 trong 2 trường `document_chunk_id` hoặc `external_query_record_id` có giá trị (`CHECK (num_nonnulls(document_chunk_id, external_query_record_id) = 1)`).
- **Format hiển thị Frontend:** Câu trả lời của Agent có gắn nhãn đánh số `[1]`, `[2]`. Khi bấm vào `[1]`:
  - Nếu là tài liệu: Mở viewer PDF, nhảy đến đúng trang (`page_number`), highlight vùng chữ theo `bounding_boxes`.
  - Nếu là dữ liệu hệ thống: Mở drawer hiển thị chi tiết JSON và thời điểm truy vấn từ CIC/T24.
- **Xử lý thiếu bằng chứng:** Nếu không tìm thấy thông tin trong tài liệu hồ sơ lẫn hệ thống ngoài, Agent **bắt buộc** trả về thông điệp tiêu chuẩn: *"Tài liệu và dữ liệu hiện có trong hồ sơ không có thông tin để trả lời câu hỏi này"* và đánh dấu trạng thái kết luận là `INSUFFICIENT_EVIDENCE`.

---

## 7. CHI TIẾT LOGIC CÁC USE CASE CỐT LÕI

### UC-00: Đăng nhập & Điều hướng (Log In)
- Input: `username`, `password`.
- Logic: Kiểm tra `password_hash` (bcrypt/argon2), kiểm tra `is_active == true`.
- Output: JWT Token chứa `user_id`, `role` (`ADMIN` hoặc `ANALYST`). Frontend điều hướng vào dashboard phù hợp.

### UC-01: Quản lý hồ sơ vay (Manage Loan Applications)
- **Tiếp nhận từ LOS:** Khi hồ sơ từ LOS onboarded (`status = 'ONBOARDED'`), Admin thấy danh sách kèm thông tin công ty (`Company`).
- **Tạo Workspace:** Admin bấm "Xử lý" -> Hệ thống tạo bản ghi `workspaces` liên kết 1-1 với `credit_applications`. Cập nhật trạng thái `workspaces.status = 'CREATED'`, `credit_applications.status = 'IN_PROCESSING'`.
- **Đóng hồ sơ:** Admin xác nhận đóng hồ sơ -> `workspaces.status = 'CLOSED'`, `credit_applications.status = 'CLOSED'`. Mọi quyền truy cập của Analyst vào workspace này lập tức bị khóa (UC-02/UC-06/UC-07 chặn).

### UC-02: Phân công chuyên viên (Assign Analyst to Workspace)
- Admin gán chuyên viên: Tạo `workspace_assignments` với `status = 'ASSIGNED'`, `assigned_at = now()`.
- Admin hủy/thay đổi phân công: Cập nhật bản ghi cũ `unassigned_at = now()`, `status = 'REVOKED'`. Nếu gán người mới thì tạo bản ghi mới.
- Invariant: Một workspace tại một thời điểm chỉ có chuyên viên đang active (`status = 'ASSIGNED'`).

### UC-03: Quản lý cơ sở tri thức (Manage Knowledge Base)
- Tài liệu tri thức gồm nhiều phiên bản (`knowledge_document_versions`).
- Khi Admin nạp văn bản mới (hoặc sửa đổi): Tạo version mới (`version_number = max + 1`), tải file vào MinIO -> kích hoạt pipeline OCR, Chunking, Indexing.
- Vô hiệu hóa: Cập nhật `expiry_date = today`. Agent khi truy vấn RAG sẽ filter chỉ lấy các chunk thuộc version có `effective_date <= today` và (`expiry_date IS NULL` hoặc `expiry_date >= today`).

### UC-04: Xem nhật ký kiểm toán (View System Audit Logs)
- Admin tra cứu toàn bộ danh sách `external_query_records`: lọc theo ngày, hệ thống (`CIC`, `T24`), người thực hiện (`user_id` nếu người tra cứu trực tiếp hoặc `run_id` nếu Agent tra cứu).
- Dữ liệu audit là **bất biến (Immutable - Append only)**. Không có API sửa hoặc xóa audit log.

### UC-05a & UC-05b: Tra cứu trực tiếp nguồn ngoài (Direct Query CIC/T24/DMS)
- Analyst thực hiện tra cứu độc lập ngoài chat.
- Yêu cầu: Bắt buộc truyền `workspace_id`. Kiểm tra quyền chuyên viên của workspace đó.
- Giao dịch:
  1. Gửi request đến CIC/T24 Mock Gateway.
  2. Ghi nhận `external_query_records` gồm `workspace_id`, `user_id`, `lookup_key` (MST/CIF), `response_result` (JSON), `queried_at = now()`.
  3. Nếu ghi log thất bại -> Hủy giao dịch, không trả kết quả cho client.

### UC-06: Yêu cầu xác minh vấn đề (Request Issue Verification - Trọng tâm)
- **Tiền điều kiện:** Analyst thuộc workspace; Workspace đang mở; Đã mở một `ConversationThread`.
- **Luồng xử lý backend:**
  1. Tạo `interaction_turns` với `turn_status = 'RECEIVED'`, lưu `user_query`.
  2. **Scope Checking:** Dùng router LLM kiểm tra câu hỏi:
     - Nếu rỗng hoặc không liên quan tín dụng doanh nghiệp (thời tiết, giải trí...) -> cập nhật turn `status = 'OUT_OF_SCOPE'`, trả lời hướng dẫn chuẩn -> Kết thúc turn.
  3. **Khởi tạo InvestigationRun:** Tạo `investigation_runs` (`status = 'RUNNING'`), liên kết `turn.investigation_run_id = run.run_id`.
  4. **Vòng lặp ReAct:**
     - Gọi LLM với bộ Tools (Search Workspace Docs, Search Knowledge, Query CIC, Query T24, Calculator).
     - Ghi nhận `iteration_steps += 1`.
     - Nếu gặp timeout hoặc step >= MAX_STEPS (VD: 10 steps) -> Dừng vòng lặp với lý do `MAX_STEPS_EXCEEDED`.
     - Nếu người dùng bấm cancel qua WebSocket -> Ghi nhận `termination_reason = 'USER_ABORTED'`, hủy bỏ tác vụ.
  5. **Fact Synthesis & Evidence Extraction:**
     - Bóc tách nội dung bằng chứng -> Tạo `evidences`.
     - Bóc tách quote thực tế -> Tạo `citations`.
     - Trỏ nguồn -> Tạo `citation_references` (link chunk hoặc external record).
  6. **Cập nhật Turn & Run:**
     - Lưu `turn.final_answer`, `turn.status = 'COMPLETED'`.
     - `run.status = 'COMPLETED'`, `run.completed_at = now()`, `termination_reason = 'GOAL_REACHED'`.
  7. Trả lời stream qua SSE/WebSocket cho giao diện người dùng.

### UC-07: Xem trích dẫn bằng chứng (View Evidence Citations)
- Khi người dùng click vào citation token `[i]` trên UI:
  - Backend truy vấn `citations` JOIN `citation_references` JOIN `document_chunks` (hoặc `external_query_records`).
  - Trả về: `quote_snippet`, `page_number`, `bounding_boxes`, `raw_storage_uri` (hoặc JSON payload nếu là T24/CIC).

### UC-08: Quản lý câu hỏi đáp đã lưu (Manage Saved Q&A - Bookmarks)
- Tạo bookmark: Insert vào `bookmarks(user_id, turn_id, note)`.
- Unique constraint: `UNIQUE (user_id, turn_id)`. Nếu bấm lần 2 thì coi như toggle hoặc báo đã lưu.
- Xóa bookmark: Xóa theo `bookmark_id` (chỉ user tạo mới được xóa).

### UC-09: Gửi phản hồi câu trả lời (Submit Answer Feedback)
- Lưu vào `feedbacks(user_id, turn_id, rating, reasons, comment)`.
- Rating: `'GOOD'` hoặc `'BAD'`.
- Nếu `'BAD'`: Mảng `reasons` bắt buộc chứa ít nhất 1 giá trị thuộc `feedback_reason_enum`:
  - `WRONG_CITATION` (Trích dẫn sai nguồn)
  - `HALLUCINATED_EVIDENCE` (Bằng chứng bịa đặt/không có thật)
  - `MISSING_EVIDENCE` (Thiếu bằng chứng xác thực)
  - `OUTDATED_SOURCE` (Dùng tài liệu/quy định hết hiệu lực)
  - `CALCULATION_ERROR` (Sai số liệu tính toán)
  - `WRONG_SCOPE_AGGREGATION` (Gộp sai phạm vi)
  - `UNJUSTIFIED_REASONING` (Lập luận chưa thuyết phục)
  - `POLICY_VIOLATION` (Vi phạm quy định tín dụng)
  - `CONTRADICTORY_CONCLUSION` (Kết luận mâu thuẫn dữ liệu)
  - `OTHER` (Khác)

### UC-10: Quản lý Workspace & Hội thoại (Workspaces & Conversations)
- `conversation_threads`: Tạo mới thread trong workspace, đổi tên thread, lấy danh sách thread kèm tin nhắn cuối.
- Khi tải lại thread cũ: Load danh sách `interaction_turns` kèm `evidences` và `citations`.

---

## 8. PIPELINE XỬ LÝ TÀI LIỆU & RAG (DOCUMENT & INGESTION SPECS)

### 8.1. Cơ chế chống trùng lặp tài liệu
- Khi file được upload lên MinIO: Tính toán mã băm `content_hash = SHA256(file_bytes)`.
- Kiểm tra trong bảng `document_contents`:
  - Nếu đã tồn tại `content_hash`: Tái sử dụng `content_id` sẵn có, bỏ qua bước OCR/Chunking/Embedding tốn kém.
  - Nếu chưa có: Tạo mới `document_contents`, lưu đường dẫn MinIO vào `raw_storage_uri`.

### 8.2. Cấu trúc Chunking & Embedding
- **Chunking Strategy:**
  - Chia nhỏ văn bản theo đoạn logic (Paragraph/Semantic chunking), kích thước mục tiêu 500 - 800 tokens, overlap 100 - 150 tokens.
  - Lưu trữ `page_number` và `paragraph_index`.
  - Lưu trữ `bounding_boxes` dạng JSON: `{"x": float, "y": float, "width": float, "height": float, "page": int}` để UI vẽ vùng chọn chữ nổi bật trên bản scan PDF.
- **Embedding:**
  - Mô hình Embedding: `vector(1024)` (Khuyến nghị: BAAI/bge-m3 hoặc text-embedding-3-large giới hạn 1024 chiều).
  - Đánh chỉ mục PostgreSQL: `HNSW` với hàm khoảng cách `vector_cosine_ops`.
  - Query SQL mẫu:
    ```sql
    SELECT chunk_id, chunk_text, page_number, bounding_boxes,
           1 - (embedding <=> :query_vector) AS similarity_score
    FROM document_chunks
    WHERE content_id = :content_id
    ORDER BY embedding <=> :query_vector
    LIMIT :top_k;
    ```

---

## 9. ĐẶC TẢ TÍCH HỢP HỆ THỐNG NGOÀI (EXTERNAL INTEGRATIONS)

Hệ thống kết nối đến 4 hệ thống ngoại vi theo mô hình Mock/Gateway Adapter:

```
┌────────────────────────────────────────────────────────────────────────┐
│                        External Gateways                               │
├──────────────┬──────────────────┬──────────────────┬───────────────────┤
│ Gateway      │ Dữ liệu cung cấp │ Khóa tìm kiếm    │ Ghi chú           │
├──────────────┼──────────────────┼──────────────────┼───────────────────┤
│ LOS Gateway  │ Danh sách hồ sơ, │ application_id,  │ Pull/Webhook định │
│              │ số tiền vay, Cty │ tax_code         │ kỳ đồng bộ hồ sơ  │
├──────────────┼──────────────────┼──────────────────┼───────────────────┤
│ DMS Gateway  │ File PDF BCTC,   │ doc_id, doc_url  │ Download/Stream   │
│              │ GPKD, Đơn xin vay│                  │ file gốc          │
├──────────────┼──────────────────┼──────────────────┼───────────────────┤
│ CIC Gateway  │ Lịch sử quan hệ  │ tax_code         │ Trả JSON nhóm nợ  │
│              │ tín dụng, nợ xấu │                  │ 1-5, dư nợ 5 năm  │
├──────────────┼──────────────────┼──────────────────┼───────────────────┤
│ T24 Gateway  │ Số dư, hạn mức,  │ cif_code,        │ Trả JSON tài khoản│
│              │ sao kê giao dịch │ account_number   │ và biến động dư nợ│
└──────────────┴──────────────────┴──────────────────┴───────────────────┘
```
**Quy tắc chung:** Mọi lời gọi đến `CIC Gateway` và `T24 Gateway` phải được bọc trong hàm ghi log:
```python
async def query_external(workspace_id, system_code, lookup_key, run_id=None, user_id=None):
    # 1. Kiểm tra trạng thái hệ thống ngoài (HEALTHY / UNAVAILABLE / MAINTENANCE)
    # 2. Gọi API adapter
    # 3. Ghi vào database: external_query_records
    # 4. Trả về kết quả JSON
```

---

## 10. YÊU CẦU PHI CHỨC NĂNG & RÀNG BUỘC HIỆU NĂNG (NFRs)

1. **Hiệu năng (NFR-001):**
   - Phản hồi tác vụ thường (tra cứu, mở workspace): $p95 \le 3$ giây.
   - Phản hồi ban đầu của AI Agent: Bắt đầu hiển thị trạng thái suy luận (thinking stream) trong $\le 2$ giây sau khi gửi câu hỏi.
   - Giới hạn điều tra an toàn: Tối đa 10 bước lặp (`MAX_STEPS = 10`), timeout mỗi lượt điều tra 90 giây. Khi chạm mốc phải dừng an toàn (`MAX_STEPS_EXCEEDED` hoặc `TIMEOUT`) và kết luận trên lượng bằng chứng đã thu thập được.
2. **Bảo mật & Ủy quyền (NFR-002):**
   - Quyền hạn Agent: **Read-Only 100%**. Không có tool nào có quyền ghi/sửa dữ liệu ngân hàng hay xóa dữ liệu người dùng.
   - Mã hóa mật khẩu: Bcrypt / Argon2id.
   - JWT Access Token hết hạn sau 8 - 12 tiếng.
3. **Độ tin cậy & Chống lỗi (NFR-003 & NFR-004):**
   - Khi 1 nguồn ngoài (CIC hoặc T24) bị lỗi gián đoạn hoặc timeout: Agent bỏ qua nguồn đó, tiếp tục điều tra từ các nguồn còn lại, và nêu rõ trong phần trả lời: *"Nguồn CIC tạm thời không phản hồi; kết luận dưới đây dựa trên dữ liệu nội bộ T24 và BCTC"*.
   - Mọi số liệu tỷ lệ tài chính, cộng trừ nhân chia bắt buộc thông qua function/tool tính toán chuyên dụng, không dùng text generation của LLM để tính nhẩm.

---

## 11. KHUYẾN NGHỊ STACK CÔNG NGHỆ TRIỂN KHAI CODE (TECH STACK RECOMMENDED)

- **Backend Core:** Python (FastAPI / Asynchronous) - Tối ưu cho AI Agent, LangChain / LlamaIndex / LangGraph, xử lý RAG và tính toán số học.
- **CSDL & Vector Engine:** PostgreSQL 15+ cài sẵn extension `pgvector` (đã có file `schema.sql`).
- **Object Storage:** MinIO (S3 compatible) để lưu file PDF, file đính kèm và OCR result.
- **LLM Serving & Model:**
  - LLM: `Qwen2.5-14B-Instruct` hoặc `Qwen2.5-32B-Instruct` (INT8 quantized qua vLLM / Ollama self-hosted) hoặc OpenAI / Claude / Gemini API tùy cấu hình môi trường.
  - Embedding: `bge-m3` (đa ngôn ngữ, 1024 dims).
- **Observability:** Langfuse Docker Container để log toàn bộ token, latency, chi phí và tool execution tree của Agent.
- **Frontend:** React (Next.js hoặc Vite + Tailwind / Vanilla CSS) với layout chia 3 cột:
  - Cột 1: Danh sách Workspace & Lịch sử hội thoại.
  - Cột 2: Khung chat điều tra tín dụng (Interactive Chat & Citation Links).
  - Cột 3: Trình duyệt tài liệu nguồn / Dữ liệu đối chiếu JSON (Evidence Viewer).
