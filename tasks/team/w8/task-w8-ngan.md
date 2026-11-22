# Kế hoạch & Đặc tả Công việc Tuần 8 (Week 8 Task Specification)
**Phân hệ:** Khung Điều tra Đa bước ReAct (`AgentLoop` Phase 1 MVP), Hệ thống 5 Công cụ Điều tra (`list_documents`, `search_documents`, `query_cic`, `query_t24`, `calculate`), Trích dẫn Đa hình (`DocumentChunk` XOR `ExternalQueryRecord`) & Bộ Dữ liệu Kịch bản Thực tế — Nhánh `dev/ngan`  
**Căn cứ kiến trúc:**
- [`note-local/plan/agent loop/agent-implement/phase1-mvp/phase1-implementation-plan.md`](../../../note-local/plan/agent%20loop/agent-implement/phase1-mvp/phase1-implementation-plan.md)
- [`note-local/plan/agent loop/agent-implement/phase1-mvp/phase1-enhanceTool/phase-1-enhaneTool-implement-plan.md`](../../../note-local/plan/agent%20loop/agent-implement/phase1-mvp/phase1-enhanceTool/phase-1-enhaneTool-implement-plan.md)
- [`note-local/plan/agent loop/agent-implement/phase1-mvp/enhance/agent-retrieval-query-expansion-report.md`](../../../note-local/plan/agent%20loop/agent-implement/phase1-mvp/enhance/agent-retrieval-query-expansion-report.md)

**Mục tiêu trọng tâm Tuần 8:** Nâng cấp `InvestigationRun` từ mức khung dừng ở Bước 0 (Tuần 7) lên **vòng lặp ReAct Agent điều tra đa bước hoàn chỉnh (Phase 1 MVP + Enhance Tools)**: **Tự động bơm ngữ cảnh tĩnh hồ sơ vay (`Workspace Context Header - LOS`) $\rightarrow$ Khám phá danh mục tài liệu (`list_documents`) $\rightarrow$ Tìm kiếm kết hợp Vector + Smart Keyword & Mở rộng thuật ngữ kế toán (`search_documents`) $\rightarrow$ Đối chiếu hệ thống ngoài có ghi vết kiểm toán bất biến (`query_cic`, `query_t24`) $\rightarrow$ Tính toán chỉ số tài chính an toàn bằng AST (`calculate`) $\rightarrow$ Kiểm soát ngân sách & tổng hợp cưỡng bức khi chạm trần (`Force Final Synthesis`) $\rightarrow$ Kiểm duyệt đầu ra bằng Parser & Guardrail chống bịa nguồn $\rightarrow$ Lưu trữ chuỗi bằng chứng và trích dẫn đa hình (`Evidence` $\rightarrow$ `Citation` $\rightarrow$ `CitationReference`) vào PostgreSQL & Log vết chi tiết lên Langfuse.**

---

## 1. Phạm vi Công việc & Ranh giới Tuần 8 (Scope & Boundaries)

### 1.1. Trong phạm vi (In-Scope)
1. **Quản lý Trạng thái (`AgentState`), Bộ nhớ Phiên (`WorkingMemory`) & Ngân sách Điều tra:**
   - Cấu hình ngân sách cho mỗi phiên điều tra (`InvestigationRun`): tối đa `agent_max_steps = 6` vòng suy luận LLM, `agent_max_tool_calls = 7` lần gọi công cụ, và `agent_timeout_seconds = 120.0`.
   - Thiết kế bộ nhớ phiên trong `AgentState` gồm 3 kênh tách biệt:
     - `working_memory: dict[str, ChunkMemoryItem]`: Lưu trữ các đoạn trích tài liệu (`chunk_id` tra cứu $O(1)$ và chống trùng lặp) từ `search_documents`.
     - `external_records: dict[str, ExternalRecordMemoryItem]`: Lưu trữ các bản ghi kiểm toán hệ thống ngoài (`record_id` từ `external_query_records`) khi gọi `query_cic` và `query_t24`.
     - `calculations: list[CalculationMemoryItem]`: Lưu trữ các phép tính số học và chỉ số tài chính từ `calculate`.
2. **Bơm Ngữ cảnh Tĩnh Hồ sơ Vay (`Workspace Context Header - LOS`):**
   - Truy vấn nhẹ 1 lần (`Workspace` $\rightarrow$ `CreditApplication` $\rightarrow$ `Company` qua khóa ngoại `Workspace.credit_application_id == CreditApplication.application_id`) khi bắt đầu phiên điều tra để dựng khối `[THÔNG TIN HỒ SƠ TÍN DỤNG HIỆN TẠI (HỆ THỐNG LOS)]` (Tên doanh nghiệp, `tax_code`, `cif_code`, người đại diện pháp luật, vốn điều lệ đăng ký, số tiền xin vay, kỳ hạn, loại hình tín dụng, mục đích vay, tài sản bảo đảm).
   - Gắn trực tiếp vào message `system` để Agent nắm sẵn định danh doanh nghiệp (`tax_code`, `cif_code`) ngay từ Bước 0 mà không tốn thêm 1 lượt gọi tool, đồng thời bảo toàn cơ chế Shared Prefix Cache (Phương án B'' từ Tuần 7).
3. **Xây dựng Bộ 5 Công cụ Điều tra Cốt lõi (Read-only Tools Layer):**
   - **`ListDocumentsTool` (`list_documents`):** Liệt kê danh mục tài liệu hồ sơ vay của doanh nghiệp (`source_documents` thuộc `workspace_id`) và văn bản quy định chính sách tín dụng nội bộ đang có hiệu lực (`knowledge_document_versions`).
   - **`SearchDocumentsTool` (`search_documents`):**
     - Cô lập dữ liệu tuyệt đối theo `workspace_id` và kho `knowledge` thông qua bước phân giải trước tập `content_ids` hợp lệ (`_resolve_content_meta_map`).
     - Tích hợp **Pre-Retrieval Accounting Query Expansion** (tự động mở rộng thuật ngữ kế toán Thông tư 200 cho BCTC), **True Hybrid Search** (`_merge_hybrid_hits` kết hợp Vector Search và Keyword Rescue), **Smart Keyword Fallback** (tách từ khóa tiếng Việt, lọc hư từ, xếp hạng theo từ đơn + cụm `bigram` khi `embedding IS NULL`), và đối sánh không dấu (**ASCII-folding**) cho tài liệu lỗi font/OCR.
     - Loại bỏ bộ lọc `document_type` ở tham số đầu vào để triệt tiêu lỗi Zero-Hit (False Negative) khi LLM truyền từ viết tắt như `"BCTC"`.
   - **`QueryCicTool` (`query_cic`):** Tra cứu báo cáo tín dụng CIC qua `ExternalGateway.cic`, tích hợp **Guardrail Định danh (UC-05a)** chống truy vấn chéo mã số thuế của doanh nghiệp khác, tự động ghi nhật ký kiểm toán bất biến vào bảng `external_query_records` qua `ExternalQueryService.record_query(run_id=...)` và trả `external_query_record_id` vào `ToolResult.sources`.
   - **`QueryT24Tool` (`query_t24`):** Tra cứu tài khoản CASA, doanh số ghi Có/Nợ (`credit_turnover`, `debit_turnover`), hạn mức nội bộ và lịch sử giao dịch trên Core Banking T24 qua `ExternalGateway.t24`, kiểm tra Guardrail `cif_code` và ràng buộc ngày `end_date >= start_date` (`ck_eqr_date_range`), ghi vết vào `external_query_records` và trả `external_query_record_id` vào `ToolResult.sources`.
   - **`CalculateTool` (`calculate`):** Tính toán biểu thức số học và công thức tài chính đa biến an toàn bằng cây cú pháp `ast.parse(..., mode="eval")` (`evaluate_safe_expression`), hỗ trợ `abs`, `round` (`_safe_round`), `min`, `max`, `sum`, chặn mã độc và bắt lỗi chia cho 0 (`ZeroDivisionError`).
4. **Prompt ReAct Đa vòng, Output Parser & Đa hình Guardrail Chống Bịa Nguồn:**
   - Nâng cấp `SYSTEM_PROMPT`, `FORCE_FINAL_SYNTHESIS_PROMPT` và `JSON_REPAIR_PROMPT` trong `prompts.py`: hướng dẫn quy trình ReAct với 5 công cụ, chiến lược tìm kiếm đa góc độ (Iterative & Multi-Angle Search), chốt chặn chống kết luận thiếu bằng chứng sớm (Anti-Premature Exit), và quy ước xuất JSON kết luận `{final_answer, insufficient_evidence, evidences}`.
   - Xây dựng `parser.py` (`parse_agent_final_output`):
     - Bóc tách JSON linh hoạt (tự động lọc bỏ thẻ `<think>...</think>` của Qwen3 và markdown fence).
     - **Guardrail Trích dẫn Đa hình (`DocumentChunk` XOR `ExternalQueryRecord`):** Đối chiếu từng trích dẫn với `state.working_memory` (`chunk_id`) và `state.external_records` (`record_id` hoặc alias `"CIC"`, `"T24"`, `lookup_key`). Loại bỏ 100% mọi ID bịa đặt không nằm trong bộ nhớ phiên và đảm bảo mỗi `ParsedCitation` tuân thủ nghiêm ngặt quy tắc XOR (`chunk_id` HOẶC `external_query_record_id`).
5. **Vòng lặp Điều phối ReAct (`AgentLoop`) & Lưu trữ CSDL trong `InvestigationService`:**
   - Nâng cấp `AgentLoop.run(state)` chạy vòng lặp `while` đa bước, phát sự kiện SSE thời gian thực cho từng bước suy luận và từng lần gọi công cụ (`phase="tool_execution"` với thông điệp tiếng Việt thân thiện), mở child span `tool:{tc.name}` trên Langfuse, hỗ trợ 1 nhịp sửa lỗi JSON (`_attempt_json_repair`) và tổng hợp cưỡng bức khi chạm trần (`_force_final_synthesis`).
   - Cập nhật `InvestigationService.complete_run_and_turn()` lưu toàn bộ chuỗi `Evidence` $\rightarrow$ `Citation` $\rightarrow$ `CitationReference` (đa hình `document_chunk_id` XOR `external_query_record_id`) vào PostgreSQL trong cùng một transaction và ghi nhận metadata đầy đủ lên Langfuse.
6. **Làm giàu Dữ liệu Kịch bản (Mock JSON CIC/T24 & Script Seed Chunks vào Docker PostgreSQL):**
   - Làm giàu `seed/cic/credit_reports.json` và `seed/t24/accounts.json` cho 2 hồ sơ thực tế trong DB (**Công ty Cổ phần Thép Hoà Bình** `0101234567` / `CIF000001` và **Công ty TNHH Thực phẩm Sao Mai** `0309876543` / `CIF000002`).
   - Xây dựng script idempotent `scripts/seed_phase1_demo_chunks.py` nạp đầy đủ văn bản Quy định chính sách cấp tín dụng nội bộ 2025 (`knowledge_*`) và các `document_contents` + `document_chunks` cho các Workspace trong Docker PostgreSQL (`credit-postgres-1`).

### 1.2. Ngoài phạm vi Tuần 8 (Out-of-Scope)
- **Không can thiệp pipeline Ingestion / OCR / Chunking** của thành viên khác (dữ liệu tài liệu demo được nạp qua script seed chuẩn schema trên các bảng `document_contents` và `document_chunks`).
- **Không thay đổi giao diện Frontend (`frontend/user-app`, `frontend/admin-app`):** Giữ nguyên hợp đồng sự kiện SSE (`run_started`, `step`, `token`, `final`, `canceled`) đã hoàn thiện ở Tuần 7 để Frontend tự động hiển thị mượt mà từng bước gọi Tool của Agent.
- **Không can thiệp phân hệ Admin Portal (`credit`, `identity/users`).**

---

## 2. Thiết kế Kiến trúc & Luồng Thực thi ReAct Agent (End-to-End Architecture)

### 2.1. Sơ đồ Luồng Thực thi Vòng lặp Điều tra Đa bước (`AgentLoop` & 5 Core Tools)

```mermaid
flowchart TD
    Start["InvestigationService.execute_step0_for_turn / stream<br/>(workspace_id, turn_id, run_id)"] --> LoadHeader["Đọc Workspace Context Header từ DB:<br/>workspaces -> credit_applications -> companies<br/>(Tên DN, MST, CIF, Vốn ĐL, Số tiền vay, Kỳ hạn, Mục đích...)"]
    LoadHeader --> InjectPrompt["Gắn khối [THÔNG TIN HỒ SƠ TÍN DỤNG HIỆN TẠI (HỆ THỐNG LOS)]<br/>vào cuối message system của state.messages"]
    InjectPrompt --> InitTools["build_default_tools(workspace_id, run_id):<br/>1. list_documents (DMS Workspace & Knowledge Base)<br/>2. search_documents (Vector + Hybrid & Smart Keyword + Query Expansion)<br/>3. query_cic (MockCicClient + ExternalQueryService Audit)<br/>4. query_t24 (MockT24Client + ExternalQueryService Audit)<br/>5. calculate (Safe Python AST Evaluator)"]

    InitTools --> LoopCheck{"AgentLoop.run(state)<br/>state.check_limits()<br/>(steps < 6, tool_calls < 7, timeout < 120s)"}

    LoopCheck -- "Chưa chạm trần" --> CallLLM["Gọi LLM (self.llm.chat)<br/>messages + 5 tools spec<br/>(Langfuse Generation: agent_step_N)"]
    CallLLM --> HasTool{"res.tool_calls<br/>khác rỗng?"}

    HasTool -- "Có gọi Tool (Bước trung gian)" --> AppendAsst["Append message assistant (kèm tool_calls)<br/>vào state.messages"]
    AppendAsst --> ExecTool["Thực thi từng Tool (bọc try/except + Langfuse child span):<br/>Phát SSE: type='step', phase='tool_execution'"]
    ExecTool --> IngestMem["Nạp ToolResult.sources vào AgentState:<br/>- state.working_memory[chunk_id] = ChunkMemoryItem<br/>- state.external_records[record_id] = ExternalRecordMemoryItem<br/>- state.calculations.append(CalculationMemoryItem)<br/>Append message role='tool'"]
    IngestMem --> LoopCheck

    LoopCheck -- "Chạm trần (MAX_STEPS_EXCEEDED / TIMEOUT)" --> ForceFinal["Force Final Synthesis (_force_final_synthesis):<br/>Phát SSE phase='force_final_synthesis'<br/>Gọi LLM lần cuối với FORCE_FINAL_SYNTHESIS_PROMPT (tools=None)"]

    HasTool -- "Không gọi thêm Tool (Kết luận)" --> ParseOut["Output Parser & Đa hình Guardrail (parser.py):<br/>1. Lọc <think>...</think> & bóc tách JSON (hỗ trợ 1 nhịp JSON Repair)<br/>2. Đối chiếu chunk_id với state.working_memory<br/>3. Đối chiếu record_id (hoặc alias CIC/T24) với state.external_records<br/>4. Đảm bảo XOR: chunk_id HOẶC external_query_record_id"]
    ForceFinal --> ParseOut

    ParseOut --> EmitToken["Phát nội dung final_answer sạch (Markdown)<br/>qua SSE: type='token'"]
    EmitToken --> SaveDB["InvestigationService.complete_run_and_turn():<br/>1. Lưu Evidence -> Citation -> CitationReference (XOR) vào PostgreSQL<br/>2. Chốt InvestigationRun & InteractionTurn<br/>3. Cập nhật Langfuse Trace/Span & Phát SSE: type='final'"]
```

### 2.2. Bảng Quy ước Lý do Kết thúc (`TerminationReason`) & Trích dẫn Đa hình (`CitationReference`)

| Kịch bản kết thúc phiên điều tra | Điều kiện kích hoạt trong `AgentLoop` | `Run.status` | `Run.termination_reason` | Ràng buộc lưu trữ `CitationReference` trong PostgreSQL |
| :--- | :--- | :---: | :---: | :--- |
| **Đã thu thập đủ bằng chứng & trả lời thành công** | `tool_calls_count > 0` và `insufficient_evidence == False` | `COMPLETED` | `GOAL_REACHED` | Lưu các `Evidence` có ít nhất 1 `ParsedCitation` hợp lệ: trích dẫn tài liệu có `document_chunk_id != NULL, external_query_record_id = NULL`; trích dẫn CIC/T24 có `document_chunk_id = NULL, external_query_record_id != NULL`. |
| **Hồ sơ không có thông tin sau khi đã tra cứu** | LLM đặt `"insufficient_evidence": true` (hoặc mẫu câu từ chối chuẩn) sau khi đã tìm kiếm nhiều góc độ | `COMPLETED` | `INSUFFICIENT_EVIDENCE` | Không lưu trích dẫn bịa đặt; ghi nhận trung thực phạm vi các tài liệu đã kiểm tra. |
| **Trả lời trực tiếp từ ngữ cảnh tĩnh (0 Tool call)** | `tool_calls_count == 0` và `insufficient_evidence == False` | `COMPLETED` | `ANSWERED_FROM_CONTEXT` | Câu hỏi chỉ hỏi thông tin định danh có sẵn trên LOS Header (không phát sinh bản ghi `Evidence` từ tool). |
| **Chạm trần số bước / số lần gọi Tool** | `step >= max_steps (6)` hoặc `tool_calls_count >= max_tool_calls (7)` $\rightarrow$ chạy `Force Final Synthesis` | `COMPLETED` | `MAX_STEPS_EXCEEDED` | Vẫn parse JSON và lưu đầy đủ các `Evidence` / `CitationReference` hợp lệ đã thu thập được trong `working_memory` và `external_records`. |
| **Quá thời gian xử lý tối đa** | `time.monotonic() >= deadline_monotonic (120s)` $\rightarrow$ chạy `Force Final Synthesis` | `COMPLETED` | `TIMEOUT` | Tổng hợp phần đã kiểm tra được kèm các trích dẫn hợp lệ trong bộ nhớ phiên. |
| **Chuyên viên bấm nút Hủy (Cancel)** | Bắt `asyncio.CancelledError` hoặc gọi endpoint `/cancel` | `CANCELED` | `USER_ABORTED` | Dừng phiên ngay lập tức, đồng bộ `Turn.status = CANCELED` và `Run.status = CANCELED`. |

---

## 3. Chi tiết Các Hạng mục Đã Triển khai Backend (`backend/app`)

### 3.1. Quản lý Ngân sách, Bộ nhớ Phiên Đa nguồn (`AgentState`) & Cấu hình `SEED_DIR`
- **Files:**
  - `backend/app/core/config.py`
  - `backend/app/modules/investigation/agent/state.py`
- **Nội dung:**
  - Trong `config.py`: Thiết lập `agent_max_steps: int = 6`, `agent_max_tool_calls: int = 7`, `agent_timeout_seconds: float = 120.0`. Bổ sung `@field_validator("seed_dir", mode="after")` (`_resolve_seed_dir`) tự động phân giải đường dẫn tương đối `SEED_DIR=../seed` theo thư mục `backend/`, đảm bảo chạy lệnh từ root repo hay từ `backend/` đều nạp đúng thư mục `seed/`.
  - Trong `state.py`:
    - Định nghĩa `ChunkMemoryItem` (lưu `chunk_id`, `content_id`, `doc_id`, `doc_title`, `document_type`, `source_scope`, `page_number`, `quote`, `distance`).
    - Định nghĩa `ExternalRecordMemoryItem` (lưu `record_id`, `system_code` `"CIC"`/`"T24"`, `lookup_key`, `summary_quote`, `response_status`).
    - Định nghĩa `CalculationMemoryItem` (lưu `formula_name`, `expression`, `variables`, `result`, `unit`, `period`).
    - Định nghĩa `ParsedCitation` với kiểm tra ràng buộc XOR chặt chẽ trong `__post_init__()`: bắt buộc có đúng 1 trong 2 trường `chunk_id` hoặc `external_query_record_id` (khớp 100% với `CHECK (num_nonnulls(document_chunk_id, external_query_record_id) = 1)` của bảng `citation_references`).
    - Cập nhật `AgentState.check_limits()` kiểm tra đồng thời `step >= max_steps`, `tool_calls_count >= max_tool_calls` và `deadline_monotonic`.

### 3.2. Bộ 5 Công cụ Điều tra (`backend/app/modules/investigation/tools/`)
- **Files:**
  - `backend/app/modules/investigation/tools/list_documents.py` *(Tạo mới)*
  - `backend/app/modules/investigation/tools/search_documents.py` *(Tạo mới & Nâng cấp)*
  - `backend/app/modules/investigation/tools/query_cic.py` *(Tạo mới)*
  - `backend/app/modules/investigation/tools/query_t24.py` *(Tạo mới)*
  - `backend/app/modules/investigation/tools/calculate.py` *(Tạo mới)*
  - `backend/app/modules/investigation/tools/__init__.py` *(Chỉnh sửa)*
- **Nội dung:**
  1. **`ListDocumentsTool` (`list_documents.py`):**
     - Truy vấn danh sách tài liệu thuộc hồ sơ vay (`source_documents` nối trái với `document_contents` theo `workspace_id`) và văn bản quy định chính sách tín dụng nội bộ đang còn hiệu lực (`knowledge_document_versions` nối với `knowledge_documents`, `knowledge_categories`, `document_contents`).
  2. **`SearchDocumentsTool` (`search_documents.py`):**
     - **Cô lập dữ liệu 100%:** Luôn phân giải tập `content_ids` hợp lệ thuộc `workspace_id` hiện tại và/hoặc kho `knowledge` trước khi tìm kiếm; nếu không có tài liệu hợp lệ thì trả về danh sách rỗng ngay lập tức.
     - **Mở rộng thuật ngữ kế toán (`_expand_query_for_embedding`):** Tự động nhận diện các truy vấn khoản mục BCTC ngắn (trái phiếu, tiền gửi, vốn điều lệ, nợ vay, phải thu, tồn kho, khấu hao) và mở rộng thêm tên chỉ tiêu chuẩn theo Thông tư 200 trước khi nhúng vector.
     - **True Hybrid Search (`_merge_hybrid_hits`) & Smart Keyword Fallback (`_keyword_fallback_search`):** Luôn kết hợp kết quả Vector Search và Keyword Search; đẩy các chunk chứa từ khóa thuyết minh thực tế lên trước các vector hit nhiễu (`distance > 0.38`). Khi câu truy vấn dài hoặc chunk có `embedding IS NULL`, tự động tách token từ khóa tiếng Việt (`_extract_search_keywords`, lọc bỏ hư từ `_VI_STOPWORDS`), hỗ trợ đối sánh cả có dấu lẫn không dấu (`_strip_accents`) và xếp hạng theo số từ khóa đơn + cụm từ đôi (`bigram`).
     - **Tăng độ phủ & Chống Zero-Hit:** Nâng `DEFAULT_TOP_K = 8`, `MAX_TOP_K = 15` và loại bỏ tham số lọc `document_type` ở đầu vào để ngăn lỗi LLM tự truyền từ viết tắt `"BCTC"` làm rơi tài liệu.
  3. **`QueryCicTool` (`query_cic.py`):**
     - Tự động tra cứu `Company.tax_code` của `workspace_id` hiện tại nếu LLM bỏ trống; nếu LLM truyền `tax_code` của doanh nghiệp khác, chặn ngay bằng **Guardrail Định danh (UC-05a)**.
     - Gọi `ExternalGateway.cic.get_credit_report(lookup_tax_code)` và ghi bản ghi kiểm toán bất biến vào bảng `external_query_records` qua `ExternalQueryService.record_query(system_code="CIC", run_id=self.run_id, ...)`.
     - Sinh câu tóm tắt `_build_cic_summary_quote(...)` và trả `external_query_record_id` trong `ToolResult.sources`.
  4. **`QueryT24Tool` (`query_t24.py`):**
     - Kiểm tra Guardrail `cif_code` theo `workspace_id` (tự động chuyển sang `company.cif_code` nếu LLM lỡ truyền `company.tax_code` của chính doanh nghiệp đó vào ô `cif_code`, và chặn mọi mã của doanh nghiệp khác).
     - Kiểm tra định dạng ngày ISO và ràng buộc `end_date >= start_date` để tuân thủ `ck_eqr_date_range`.
     - Gọi `ExternalGateway.t24.get_accounts(...)`, tổng hợp nhanh tổng số dư CASA và tổng doanh số ghi Có/Nợ qua `_summarize_t24_accounts()`, ghi vết vào `external_query_records` và đính kèm `external_query_record_id` vào `ToolResult.sources`.
  5. **`CalculateTool` (`calculate.py`):**
     - Duyệt cây cú pháp AST an toàn (`evaluate_safe_expression`), hỗ trợ biến đầu vào `variables`, các phép toán số học và hàm cơ bản (`abs`, `_safe_round`, `min`, `max`, `sum`), giới hạn số mũ `MAX_EXPONENT = 1000`, bắt lỗi chia cho 0 và lưu kết quả vào `ToolResult.sources`.
  6. **Đăng ký Công cụ (`tools/__init__.py`):**
     - Hàm `build_default_tools(workspace_id, *, run_id=None, embedder=None)` trả về đầy đủ bộ 5 công cụ read-only.

### 3.3. Prompt ReAct, Ngữ cảnh LOS Header & Đa hình Output Parser (`prompts.py` & `parser.py`)
- **Files:**
  - `backend/app/modules/investigation/agent/prompts.py`
  - `backend/app/modules/investigation/agent/parser.py`
- **Nội dung:**
  - Trong `prompts.py`:
    - Cập nhật `SYSTEM_PROMPT` dạy Agent khai thác khối `[THÔNG TIN HỒ SƠ TÍN DỤNG HIỆN TẠI (HỆ THỐNG LOS)]`, phối hợp 5 công cụ điều tra, mở rộng từ khóa kế toán, tìm kiếm đa vòng (Iterative & Multi-Angle Search), cấm bỏ cuộc sớm sau 1 lần gọi tool hẹp (Anti-Premature Exit), và xuất JSON kết luận đa nguồn (`chunk_id` cho tài liệu, `record_id` cho CIC/T24).
    - Bổ sung `format_workspace_context_header(workspace, application, company)` và `build_system_prompt_with_workspace(workspace_header)`.
    - Bổ sung `FORCE_FINAL_SYNTHESIS_PROMPT` và `JSON_REPAIR_PROMPT`.
  - Trong `parser.py`:
    - Xây dựng `parse_agent_final_output(raw_text, working_memory, external_records=None)`.
    - Tự động xóa khối `<think>...</think>` (`strip_thinking_tags`) và bóc tách JSON an toàn (`extract_json_object`).
    - Xây dựng bảng tra cứu kép `chunk_lookup` và `record_lookup` (hỗ trợ cả UUID, alias `"CIC"`/`"T24"` và cross-check khi LLM đặt nhầm `record_id` hoặc `"T24"` vào trường `chunk_id`).
    - Loại bỏ hoàn toàn mọi trích dẫn không khớp bộ nhớ phiên (`dropped_citation_ids`), tự động điền `quote_snippet` từ `quote` hoặc `summary_quote` nếu trống, và hỗ trợ liên kết dự phòng (`_build_fallback_evidences_from_answer`) khi LLM quên xuất mảng `evidences`.

### 3.4. Vòng lặp `AgentLoop` & Lưu trữ Bằng chứng Đa hình trong `InvestigationService`
- **Files:**
  - `backend/app/modules/investigation/agent/loop.py`
  - `backend/app/modules/investigation/services/investigation_service.py`
- **Nội dung:**
  - Trong `loop.py`:
    - Thực thi vòng lặp ReAct đa bước với `self.llm.chat(state.messages, tools=tool_specs, ...)`, phát sự kiện SSE `step` với thông điệp tiếng Việt rõ ràng cho cả 5 công cụ (`_TOOL_DISPLAY_MESSAGES`).
    - Mở và đóng child span Langfuse (`tool:{tc.name}`) cho từng lần chạy tool; nạp kết quả từ `tool_res.sources` vào `state.working_memory`, `state.external_records` và `state.calculations` qua `_ingest_tool_sources()`.
    - Hỗ trợ 1 nhịp sửa lỗi định dạng JSON (`_attempt_json_repair`) và nhánh dừng mượt mà khi chạm trần ngân sách (`_force_final_synthesis`).
  - Trong `investigation_service.py`:
    - Bổ sung `load_workspace_context_header(workspace_id)` và `_inject_workspace_header_into_messages()` để tự động gắn thông tin LOS vào đầu phiên điều tra.
    - Khởi tạo bộ 5 công cụ kèm `run_id` qua `_init_default_tools(workspace_id, run_id=run_id)`.
    - Trong `complete_run_and_turn()`: Lưu trữ nguyên tử chuỗi `Evidence` $\rightarrow$ `Citation` $\rightarrow$ `CitationReference` (tuân thủ điều kiện XOR `has_chunk != has_ext`) vào PostgreSQL và đẩy chỉ số `tool_calls_count`, `evidences_count`, `working_memory_chunks`, `external_records_count`, `calculations_count` lên Langfuse.

### 3.5. Làm giàu Dữ liệu Kịch bản (Mock JSON CIC/T24 & Script Seed Chunks vào Docker DB)
- **Files:**
  - `seed/cic/credit_reports.json` *(Chỉnh sửa)*
  - `seed/t24/accounts.json` *(Chỉnh sửa)*
  - `scripts/seed_phase1_demo_chunks.py` *(Tạo mới)*
- **Nội dung:**
  - **Kịch bản Hồ sơ 1 — Công ty Cổ phần Thép Hoà Bình (`workspace_id = e19f2cac-ffeb-4940-b7f4-4927658ba9c7`, `tax_code = 0101234567`, `cif_code = CIF000001`):**
    - *ĐKKD & BCTC 2025:* Vốn điều lệ đăng ký **250 tỷ VND**, nhưng vốn góp thực tế tại 31/12/2025 chỉ đạt **180 tỷ VND** (thiếu **70 tỷ VND**, tỷ lệ góp đạt **72% < 80%** theo Điều 8 Quy định nội bộ). Doanh thu thuần **520 tỷ VND** (+25%), LNST **26 tỷ VND**, tổng dư nợ vay ngân hàng tự khai trên BCTC là **150 tỷ VND** (Vietcombank 90 tỷ, BIDV 60 tỷ).
    - *Báo cáo CIC (`0101234567`):* Điểm tín dụng `720` (Hạng `A-`, Nhóm nợ `1`), nhưng tổng dư nợ thực tế trên CIC là **210 tỷ VND** (phát sinh thêm khoản vay mới **60 tỷ VND** tại Techcombank ngày 20/12/2025 chưa phản ánh trên BCTC), kèm **15 tỷ VND** cam kết ngoại bảng (L/C) và **4 lượt TCTD tra cứu trong 60 ngày** (kích hoạt cảnh báo gom vốn Credit Stacking theo Điều 5 Quy định nội bộ).
    - *Core Banking T24 (`CIF000001`):* Số dư CASA **12,5 tỷ VND**, doanh số ghi Có 12 tháng (`credit_turnover_12m`) đạt **130 tỷ VND** (chỉ bằng **25%** doanh thu thuần 520 tỷ, thấp hơn ngưỡng tối thiểu **30%** tại Điều 11 Quy định nội bộ), `overdue_days = 0`.
    - *Tờ trình & TSBĐ:* Xin vay hạn mức **80 tỷ VND** (36 tháng); TSBĐ Nhà xưởng & Dây chuyền cán thép tại KCN Phố Nối A định giá **120 tỷ VND** (tỷ lệ LTV = **66,67% $\le$ 70%** đạt Điều 8 Quy định nội bộ).
  - **Kịch bản Hồ sơ 2 — Công ty TNHH Thực phẩm Sao Mai (`workspace_id = 82453cf5-31b2-4c6f-bbce-2c180257dee2`, `tax_code = 0309876543`, `cif_code = CIF000002`):**
    - Xin vay món **15 tỷ VND** tín chấp (`has_collateral = false`), tờ trình tự khai không có nợ quá hạn nhưng báo cáo CIC (`0309876543`) ghi nhận đang có **18 tỷ VND nợ Nhóm 2** (quá hạn 45 ngày) và điểm tín dụng `610` (`BB`), vi phạm điều kiện cấp tín dụng tại Điều 5 Quy định nội bộ.

---

## 4. Danh sách File Đã Tạo mới / Chỉnh sửa trong Tuần 8 (File Inventory)

### 4.1. Backend & Dữ liệu Kịch bản (`backend/`, `seed/`, `scripts/`)
1. `backend/app/core/config.py` *(Chỉnh sửa — cấu hình `agent_max_steps=6`, `agent_max_tool_calls=7`, `agent_timeout_seconds=120.0` và validator `_resolve_seed_dir`)*
2. `backend/app/modules/investigation/agent/state.py` *(Chỉnh sửa — bổ sung `ChunkMemoryItem`, `ExternalRecordMemoryItem`, `CalculationMemoryItem`, `ParsedCitation` với kiểm tra XOR, `ParsedEvidence` và nâng cấp `AgentState`)*
3. `backend/app/modules/investigation/tools/list_documents.py` *(Tạo mới — công cụ `list_documents` truy vấn danh mục tài liệu Workspace & Knowledge Base)*
4. `backend/app/modules/investigation/tools/search_documents.py` *(Tạo mới — công cụ `search_documents` với cô lập `content_ids`, Accounting Query Expansion, True Hybrid Search, Smart Keyword Fallback và ASCII-folding)*
5. `backend/app/modules/investigation/tools/query_cic.py` *(Tạo mới — công cụ `query_cic` kết nối `ExternalGateway.cic`, Guardrail MST và ghi vết kiểm toán `ExternalQueryRecord`)*
6. `backend/app/modules/investigation/tools/query_t24.py` *(Tạo mới — công cụ `query_t24` kết nối `ExternalGateway.t24`, Guardrail CIF, kiểm tra `ck_eqr_date_range` và ghi vết kiểm toán `ExternalQueryRecord`)*
7. `backend/app/modules/investigation/tools/calculate.py` *(Tạo mới — công cụ `calculate` tính toán biểu thức và chỉ số tài chính an toàn bằng AST)*
8. `backend/app/modules/investigation/tools/__init__.py` *(Chỉnh sửa — export 5 công cụ và hàm `build_default_tools(workspace_id, run_id=..., embedder=...)`)*
9. `backend/app/modules/investigation/agent/prompts.py` *(Chỉnh sửa — nâng cấp `SYSTEM_PROMPT` cho 5 công cụ + chiến lược tìm kiếm đa vòng, thêm `FORCE_FINAL_SYNTHESIS_PROMPT`, `JSON_REPAIR_PROMPT`, `format_workspace_context_header`, `build_system_prompt_with_workspace`)*
10. `backend/app/modules/investigation/agent/parser.py` *(Chỉnh sửa — triển khai `parse_agent_final_output`, lọc thẻ `<think>`, bóc tách JSON linh hoạt và Guardrail trích dẫn đa hình `chunk_id` XOR `external_query_record_id`)*
11. `backend/app/modules/investigation/agent/loop.py` *(Chỉnh sửa — triển khai vòng lặp ReAct đa bước, thực thi 5 công cụ, nạp 3 kênh bộ nhớ phiên, JSON Repair, Force Final Synthesis và child span Langfuse)*
12. `backend/app/modules/investigation/services/investigation_service.py` *(Chỉnh sửa — nạp `Workspace Context Header (LOS)`, khởi tạo 5 tools kèm `run_id`, lưu chuỗi `Evidence` $\rightarrow$ `Citation` $\rightarrow$ `CitationReference` đa hình vào DB và log metadata Langfuse)*
13. `seed/cic/credit_reports.json` & `seed/t24/accounts.json` *(Chỉnh sửa — làm giàu dữ liệu nghiệp vụ CIC và Core Banking T24 cho 2 hồ sơ doanh nghiệp)*
14. `scripts/seed_phase1_demo_chunks.py` *(Tạo mới — script Python idempotent nạp Kho quy định nội bộ `QĐ-TD-2025` và dữ liệu `document_contents`, `document_chunks` vào Docker PostgreSQL)*

### 4.2. Kiểm thử Tự động (`backend/tests/`)
1. `backend/tests/unit/test_agent_loop_phase1.py` *(Tạo mới — 14 bài unit test toàn diện kiểm thử bộ 5 công cụ, AST security, Accounting Query Expansion & Hybrid Rescue, Smart Keyword Fallback, Guardrail trích dẫn đa hình XOR, vòng lặp ReAct đa bước, Force Final Synthesis và lưu trữ CSDL trong `InvestigationService`)*
2. `backend/tests/unit/test_investigation_step0.py` *(Chỉnh sửa — đồng bộ assertion với bộ 5 công cụ mặc định của `build_default_tools` trong luồng ReAct `AgentLoop`)*

---

## 5. Tổng kết Kiểm thử, Nghiệm thu & Ranh giới Kiến trúc (Acceptance & Verification)

1. **Kiểm thử Đơn vị & Tích hợp (`pytest` & `ruff`):**
   - Toàn bộ **14/14 bài kiểm thử mới** trong `backend/tests/unit/test_agent_loop_phase1.py` và toàn bộ bộ unit test của dự án (`47 passed`) đều vượt qua 100%.
   - Kiểm tra cú pháp và chất lượng mã nguồn với `ruff check app/modules/investigation app/core/config.py tests`: **`All checks passed!`** (0 errors, 0 warnings).
2. **Kiểm thử Thực tế trên Docker PostgreSQL (`credit-postgres-1`):**
   - Đã chạy `scripts/seed_phase1_demo_chunks.py` nạp thành công 3 chunks văn bản Quy định nội bộ (`QĐ-TD-2025`) và 6 chunks tài liệu hồ sơ vay (`INDEXED`) cho 2 Workspace.
   - Đã thực thi Smoke Test End-to-End trực tiếp trên database thật (`credit-postgres-1`):
     - `load_workspace_context_header` trích xuất chính xác thông tin LOS của **Công ty Cổ phần Thép Hoà Bình** (`tax_code = 0101234567`, `cif_code = CIF000001`, vốn điều lệ `250 tỷ VND`, khoản vay đề nghị `80 tỷ VND`).
     - Các công cụ `list_documents`, `search_documents`, `query_cic`, `query_t24`, `calculate` hoạt động trơn tru; ghi nhận thành công các bản ghi kiểm toán `CIC` và `T24` vào bảng `external_query_records`.
     - Lưu thành công chuỗi `evidences` $\rightarrow$ `citations` $\rightarrow$ `citation_references` với cả 2 loại nguồn trích dẫn (`document_chunk_id` và `external_query_record_id`), tuân thủ tuyệt đối mọi ràng buộc `CHECK`, `UNIQUE`, `FOREIGN KEY` và `TRIGGER` của PostgreSQL.
3. **Tuân thủ Ranh giới Phân hệ (`AGENTS.md`):**
   - Toàn bộ thay đổi nằm gọn trong phân hệ điều tra (`backend/app/modules/investigation`, `backend/app/core/config.py`, `seed/`, `scripts/`, `backend/tests/`), không can thiệp vào `frontend/admin-app`, `credit`, hay `identity/users`.
