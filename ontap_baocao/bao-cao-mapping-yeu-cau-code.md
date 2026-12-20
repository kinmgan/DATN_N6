# Báo cáo mapping Yêu cầu ↔ Code thực tế

> Quy ước: đường dẫn BE tính từ `backend/app/`; FE tính từ `frontend/`. `modules/inv` = `modules/investigation`.
> Giá trị lấy từ [config.py](file:///c:/Users/ngant/DATN_N6/backend/app/core/config.py) (mặc định) và `backend/.env` (ghi đè). **Khi hai nơi khác nhau, `.env` thắng.**

## 0. Bảng số liệu thực tế (tra nhanh)

| Tham số | Mặc định code | `.env` hiện tại | Dùng ở |
|---|---|---|---|
| `agent_max_steps` (số vòng LLM / lượt chat) | 6 | **8** | `state.check_limits` |
| `agent_max_tool_calls` (tool tra cứu / lượt) | 12 | – | `state.lookup_calls` |
| `agent_max_calculate_calls` (`calculate` tính riêng) | 30 | – | `loop.run` |
| `agent_timeout_seconds` (cả lượt) | 120 | 120 | `state.deadline_monotonic` |
| `agent_llm_step_timeout_seconds` (1 lần gọi LLM) | 90 | – | `_build_llm_kwargs` |
| `llm_max_tokens` / `agent_final_max_tokens` | 2048 / 3072 | – | LLM call |
| `llm_context_window` | 65536 | **40960** | `context_budget` |
| `MIN_TOOL_ROUND_TOKENS` (còn < 4000 token thì ngừng gọi tool) | 4000 | – | `context_budget.py` |
| `MAX_HANDBOOK_READS_PER_STEP` | 4 | – | `loop.py` |
| `MAX_EMPTY_RESPONSE_RETRIES` | 2 | – | `loop.py` |
| `agent_checkpoint_ttl_seconds` (Redis) | 3600 | – | `checkpoint.py` |
| Khóa chạy (run lock) TTL | 60 s | – | `run_lock.py` |
| `agent_planning_enabled` | False (tắt) | – | `planner.py` |
| Model LLM | `qwen/qwen3-32b` | **`google/gemma-4-26b-a4b-it`** qua OpenRouter, `LLM_ENABLE_THINKING=false` | `llm_gateway` |
| Intent gate: ngưỡng / số lượt lịch sử | 0.75 / 6 | – | `intent_gate_service.py` |
| Hybrid search: top_k mặc định / tối đa | 5 / 15 | – | `tools/hybrid_search.py` |
| Ngưỡng khoảng cách vector tối đa | 0.68 | – | `hybrid_search.py` |
| RRF_K (trộn vector + keyword) | 60 | – | `hybrid_search.py` |
| Số ứng viên `candidate_k` | `min(max(top_k*3,24),40)` | – | `hybrid_search.py` |
| Đọc cẩm nang: tối đa ký tự / mục | 9000 | – | `tools/handbook.py` |
| `MAX_EXPONENT` của `calculate` | 1000 | – | `tools/calculate.py` |
| Trích dẫn: số từ chung tối thiểu / độ phủ | 6 / 0.5 | – | `agent/citation_reconcile.py` |
| Nguồn ngoài: timeout / retry / backoff | 10 s / 2 / 0.5 s | – | `base_client.py` |
| Circuit breaker: lỗi liên tiếp / thời gian mở | 5 / 30 s | – | `base_client.CircuitBreaker` |
| Hạn mức gọi LIVE mỗi hồ sơ/ngày | CIC **5**, T24 **20** | – | `external_query_service._check_daily_quota` |
| Đồng thời tối đa tới 1 nguồn | 4 | – | config |
| `external_mode` | mock | **mock**, riêng **DMS = real** (R2) | `external/factory.py` |
| Tự gọi CIC khi chưa có snapshot | bật ở dev/test, **tắt ở prod** | – | `cic_auto_fetch_enabled` |
| Sinh trang thẩm định: steps / tools / timeout | 12 / 16 / 360 s | – | `generation_service.appraisal_budget` |
| Sinh trang thẩm định: token / timeout 1 bước / lượt treo | 8192 / 240 s / 15 phút | – | idem |
| Chunk: ký tự / overlap | 1200 / 150 | – | `document_processing/chunker.py` |
| Embedding | `baai/bge-m3`, 1024 chiều, batch 32 | – | `embedder.py` |
| OCR: engine / DPI / min conf / ngưỡng “Cần kiểm tra” | rapid_vietocr / 200 / 0.50 / 0.80 | – | `document_processing/ocr.py` |
| OCR: ngưỡng bỏ dòng / số chữ tối thiểu trên trang / trang tối đa | 10% / 50 / 300 | – | idem |
| Worker ARQ: max_jobs / job_timeout / max_tries | 1 / 1800 s / 3 | – | `workers/arq_worker.py` |
| JWT hết hạn | 60 phút | – | `core/security.py` |
| Khóa đăng nhập sai | 5 lần/(user,IP), 20 lần/IP, cửa sổ 900 s, khóa 900 s | – | `identity/services/login_throttle.py` |
| Presigned URL tài liệu | 900 s | – | `storage/client.py` |
| Audit: `limit` mặc định / tối đa | 50 / 200 | – | `audit/dtos/audit.py` |

---

## G1. Điều tra và kết luận xác minh

### Luồng tổng quát (một câu hỏi chat)
`POST /workspaces/{id}/threads/{tid}/turns/stream` → `ConversationService.stream_turn` → **Intent Gate** (lọc ngoài phạm vi / injection) → `InvestigationService.execute_step0_for_turn` → `AgentLoop.run` (vòng ReAct: LLM → gọi tool → LLM …) → parse JSON → verify → SSE trả về.

| Mã | Yêu cầu | File / hàm | Tư duy & cách cài đặt | Giá trị thực |
|---|---|---|---|---|
| **FR-1.1** | Hỏi ngôn ngữ tự nhiên trong workspace | BE: `modules/conversation/controllers/conversation_controller.py` (`stream_thread_turn`), `conversation_service.py` (`create_turn`, `stream_turn`). FE: `components/workspace/ChatPromptBox.tsx`, `pages/workspaces/thread.tsx`, `stores/conversation.store.ts` | Hội thoại theo **thread → turn**. Mỗi turn gắn 1 “run” của agent. Chuyên viên chỉ gõ câu hỏi, không chọn nguồn. Controller dùng `require_workspace_access` nên chỉ người được giao mới hỏi được. SSE nên trả lời hiện dần. | `intent_history_max_turns=6` |
| **FR-1.2** | Tự lập kế hoạch & tra cứu nhiều nguồn | `modules/inv/agent/loop.py` → `AgentLoop.run` (L493); tools: `modules/inv/tools/` — `search_documents`, `list_documents`, `query_cic`, `query_t24`, `search_knowledge`, `read_handbook`, `calculate`; kế hoạch `agent/planner.py`; prompt `agent/prompts.py` (`SYSTEM_PROMPT`) | **Function-calling ReAct**: LLM tự chọn tool, mỗi bước có thể gọi **song song** nhiều tool (`asyncio.gather`, Pha 1-2-3 trong `run`). Có “cẩm nang nghiệp vụ” (`read_handbook`) để biết cách thẩm định. Planner (lập kế hoạch tường minh) có nhưng **đang tắt** vì model 14–32B lập kế hoạch kém. Tìm tài liệu bằng **hybrid search** = vector (pgvector) + keyword, trộn bằng RRF. | max_steps **8** (.env), tool 12, tính toán 30, timeout 120 s, top_k 5/15, RRF_K 60 |
| **FR-1.3** | Đối chiếu số liệu theo kỳ / pháp nhân / đơn vị, chỉ ra chênh lệch | Chủ yếu **prompt** `prompts.py` (quy tắc đối chiếu, Cross-Entity Guardrail L65, đọc “Đơn vị tính”); `agent/verifier.py` (`verify_final_answer`); `agent/parser.py` (`_PERIOD_RE`, `_ground_field_values`); `tools/query_cic.py`/`query_t24.py` (chỉ nhận `tax_code`/`cif_code` của workspace) | Phần này **dựa vào LLM + prompt**, code chỉ chặn rào: (1) tool CIC/T24 khóa cứng theo MST/CIF của workspace, không tra chéo doanh nghiệp; (2) `verifier` kiểm số trong câu có `[n]` có thật trong nguồn `[n]`; số có trong nguồn *khác* thì ghi `wrong_source_numbers`. Kỳ chuẩn hóa `YYYY` / `YYYY-6T` / `YYYY-QN`; tiền quy đổi ra đồng. | Regex kỳ `^\d{4}(-6T\|-Q[1-4])?$` |
| **FR-1.4** | Mọi phép tính qua công cụ | `modules/inv/tools/calculate.py` (`evaluate_safe_expression`, `CalculateTool`); `agent/verifier.py`; `loop.py` (`_unsupported_numbers`, `_annotate_unsupported`) | `calculate` phân tích bằng **`ast.parse(mode="eval")`**, chỉ cho `+ - * / % **`, hàm `abs/round/min/max/sum`; không `eval`, không gọi hàm lạ. Mỗi kết quả lưu `CalculationMemoryItem` (biểu thức + biến + kết quả) để chuyên viên kiểm chứng. **Số trong kết luận không khớp nguồn hoặc `calculate`** → cho model **1 lượt sửa** (`verify_retried`), vẫn sót thì gắn `⚠️` (`UNVERIFIED_MARK`). `calculate` **không tính** vào ngân sách tool tra cứu. | cap 30 lần, chia 0 → lỗi, mũ ≤ 1000 |
| **FR-1.5** | Trạng thái đủ/chưa đủ căn cứ + ghi chú suy luận | `agent/parser.py` (`AgentFinalOutputSchema`: `final_answer`, `insufficient_evidence`, `evidences`); `loop.py` (gán `TerminationReason`); FE `TurnMessageList.tsx` (case `INSUFFICIENT_EVIDENCE` L143) | LLM bắt buộc trả **JSON** `{final_answer, insufficient_evidence, evidences[]}`. Nếu JSON hỏng → `_attempt_json_repair`. Kết thúc gán lý do: `GOAL_REACHED / ANSWERED_FROM_CONTEXT / INSUFFICIENT_EVIDENCE / MAX_STEPS_EXCEEDED / TIMEOUT …` (`core/enums.TerminationReason`) và FE hiển thị nhãn tương ứng. | 8 giá trị `TerminationReason` |
| **FR-1.6** | Đối ứng tài liệu tham chiếu trong phản hồi | BE: `agent/citation_reconcile.py` (`reconcile_citations`), `parser.py` (`repair_quote_snippet`), `models/citation.py`, `models/evidence.py`. FE: `components/investigation/EvidenceCitationPanel.tsx`, `PhysicalDocumentViewer.tsx`, `OcrTextPane.tsx`, `ExternalRecordViewer.tsx`, `markdownRenderer.tsx` | Mỗi evidence có `chunk_id` hoặc `external_query_record_id` + `quote_snippet`. Parser **kiểm `chunk_id` có thật trong bộ nhớ làm việc** của run (bịa → bị loại); nếu trích dẫn không có thật thì bắt tra cứu lại 1 lần (`UNGROUNDED_RETRY_PROMPT`), vẫn bịa thì trả `UNGROUNDED_ANSWER_NOTICE`. `reconcile_citations` kiểm câu có chia sẻ ≥ 6 từ & phủ ≥ 50% với chunk được gắn. UI mở nguồn gốc đúng trang + bounding box. | 6 từ, 50%, retry 1 lần |
| **FR-1.7** | Thấy tiến trình, dừng được | BE: `loop.py` phát sự kiện `step` (`thinking_step_N`, `tool_execution`, `cic_confirmation_required`, `force_final_synthesis`); `api/sse.py` (`start_detached_stream`, `cancel_detached_run`); `conversation_service.cancel_turn`, `resume_turn`; `agent/checkpoint.py`, `run_lock.py`, `resume_policy.py`. FE: `StepTimeline.tsx`, `TurnMessageList.tsx` (nút **Dừng**, **Chạy tiếp**) | Agent chạy **tách khỏi kết nối HTTP** (detached stream): refresh trang vẫn gắn lại được (`GET …/turns/{id}/stream`). Sau mỗi bước ghi **checkpoint vào Redis** để hủy/lỗi rồi **chạy tiếp**. Hủy → `USER_ABORTED`, lưu câu “*(Đã dừng phản hồi theo yêu cầu…)*”. | checkpoint TTL 3600 s; lock 60 s |
| **FR-1.8** | Báo khi nguồn bị bảo mật / ngoài phạm vi | `conversation/services/intent_gate_service.py` (`classify`, `detect_prompt_injection`, `OUT_OF_SCOPE_DETERMINISTIC_MESSAGE`); `agent/safety.py` (bọc dữ liệu không tin cậy trong thẻ `DU_LIEU_TAI_LIEU`); `core/exceptions` (`CicConfirmationRequiredError`, `ExternalQuotaExceededError`, `CircuitOpenError`); FE `CicConfirmationCard.tsx` | Ngoài phạm vi → trả câu cố định, **không gọi LLM tiếp, không tạo run** (`TurnStatus.OUT_OF_SCOPE`). Prompt injection phát hiện bằng bộ regex. CIC chưa có snapshot ở prod → hỏi **xác nhận** chuyên viên (CIC thật tính phí). Hết hạn mức → thông báo rõ “đã dùng hết N lần hôm nay”. | ngưỡng 0.75; CIC 5, T24 20 lần/ngày |

---

## G2. Giấy làm việc thẩm định theo khối

Mô hình dữ liệu: **Template → Page → Section → Field** (admin định nghĩa), mỗi workspace có **page versions** (JSONB tài liệu TipTap) + **block events** (nhật ký sửa) + **generations** (mỗi lần AI sinh một section).

| Mã | File / hàm | Tư duy & cách cài đặt | Giá trị thực |
|---|---|---|---|
| **FR-2.1** Tự điền khi hồ sơ sẵn sàng | `workers/tasks/ingest_document.py` (`_refresh_workspace_readiness`), `appraisal/services/page_bootstrap.py` (`enqueue_appraisal_on_ready`, `ensure_workspace_pages`), `workers/tasks/generate_appraisal.py`, `appraisal/services/generation_service.py` (`generate_section`, `build_section_prompt`), `system_sources.py` (`collect_system_values`: lấy trực tiếp từ CIC/T24), `formulas.py` (công thức ROE, tỷ lệ… tính bằng `Decimal`, **không** qua LLM) | Khi mọi tài liệu `INDEXED/FAILED` → workspace chuyển `READY` → đẩy job sinh trang. Ô số **hệ thống** (CIC/T24, công thức) tính bằng code; ô cần đọc văn bản dùng agent với **ngân sách riêng**. Mỗi ô lưu `evidence_id` + `flags`. `fingerprint.py` băm nguồn để biết khi nào cần sinh lại. | 12 bước, 16 tool, 360 s, 8192 token |
| **FR-2.2** Hiệu chỉnh / chỉ dẫn AI / vô hiệu hóa ô | `appraisal_controller.py` (`POST /sections/{id}/generate` kèm `hint`; `/fields/{id}/disable`; `/enable`; `/pages/{id}/refresh`), `page_write_service.py` (`request_generation`, `disable_field`, `enable_field`); FE `RegenerateModal.tsx`, `DisableFieldModal.tsx`, `CellValue.tsx` | `hint` của chuyên viên được nối vào prompt sinh lại (`effective_hint`). Vô hiệu ô → AI không điền lại, chuyên viên tự nhập. Có advisory lock theo field (`pg_advisory_xact_lock`) tránh sinh đồng thời. | – |
| **FR-2.3** Làm chung, gộp theo khối, lịch sử | `page_merge.py` (`merge` — hàm thuần 3 bản base/theirs/mine), `page_write_service.save_page`, `GET /history` (`list_history`), `models/records.py` (`AppraisalPageVersion`, `AppraisalBlockEvent`); FE `ConflictDialog.tsx`, `HistoryPanel.tsx`, `AppraisalEditor.tsx`, `lib/appraisalDraft.ts` | **3-way merge theo khối cấp cao** (`attrs.blockId`). Lưu = khóa advisory theo trang → so `base_version_no` → nếu khối nào hai bên cùng sửa thì trả `conflicts` cho người lưu chọn, **không ghi đè**. Mỗi lần lưu tạo **bản mới** (`version_no+1`) và `BlockEvent` (ai, hành động gì, khi nào). Khối AI không xung đột nội dung, chỉ ẩn/hiện/thứ tự. | `MAX_DOC_BYTES=512 KB`, `MAX_DEPTH=12` |

---

## G3. Số hóa tài liệu

| Mã | File / hàm | Tư duy & cách cài đặt | Giá trị thực |
|---|---|---|---|
| **FR-3.1** | `infrastructure/document_processing/ocr.py` (`RapidVietOcrModel`, `remove_red_stamp_hsv`, `_DocumentExtractor`), `layout.py`, `table_parser.py`, `chunker.py`, `embedder.py`; `workers/tasks/ingest_document.py` (`ingest_document`, `reap_stuck_ingests`); `workspace_service.get_workspace_document_ocr_page`, `render_workspace_document_page_png`, `get_workspace_document_raw_file`; API `/workspaces/{id}/documents/{cid}/ocr`, `/file`, `/pages/{n}/render`; FE `OcrTextPane.tsx`, `OcrTable.tsx`, `PhysicalDocumentViewer.tsx` | PDF có text layer → đọc thẳng; trang ít chữ (< 50 ký tự) hoặc ảnh → **OCR RapidOCR + VietOCR**, tự xoay trang, **lọc con dấu đỏ** theo kênh HSV, tách bảng. Mỗi dòng có độ tin cậy và bounding box. Trang điểm thấp / bỏ nhiều dòng → cờ **“Cần kiểm tra”**. FE hiển thị song song bản gốc (ảnh trang) và văn bản OCR để đối chiếu. Sau OCR → chunk → embedding (bge-m3) → `document_chunks`. Worker có heartbeat Redis + cron dọn job treo. | DPI 200; conf ≥ 0.50; review < 0.80 hoặc bỏ > 10%; chunk 1200/150; retry 3, backoff 30 s |

---

## G4. Tra cứu trực tiếp

| Mã | File / hàm | Tư duy & cách cài đặt | Giá trị thực |
|---|---|---|---|
| **FR-4.1** | BE: `modules/external_query/controllers/external_query_controller.py` (`POST /cic`, `POST /t24`, `GET /context`, `/latest`, `/{record_id}`), `external_query_service.py` (`query_cic_direct`, `query_t24_direct`, `get_record_detail_for_workspace`); `workspace_controller.py` (xem tài liệu DMS, `/documents/search`). FE: `components/workspace/DirectExternalQueryTab.tsx`, `WorkspaceDocumentsTab.tsx`, `services/external-query.service.ts` | Chuyên viên tra **thẳng** DMS/CIC/T24 **không qua LLM**. Cùng service với agent nên dùng chung **snapshot cache, hạn mức, nhật ký**. Kiểm tra danh tính: `_cic_identity_check`/`_t24_identity_check` (MST/CIF phải khớp workspace). T24 lọc theo khoảng ngày (`_filter_t24_accounts_by_date`). | quota CIC 5 / T24 20 mỗi hồ sơ/ngày (giờ VN) |

---

## G5. Tiếp nhận và phân công

| Mã | File / hàm | Tư duy & cách cài đặt | Giá trị thực |
|---|---|---|---|
| **FR-5.1** Xem hồ sơ LOS, bấm xử lý, theo dõi chuẩn bị/sẵn sàng | BE: `modules/credit/controllers/credit_controller.py` (`GET /applications`, `GET /applications/events` SSE, `POST /{id}/process`, `/retry`, `/sync-los`), `credit_service.py` (`sync_los_applications`, `process_application`, `retry_application_processing`), `workspace_service.create_workspace_for_application`, `workers/tasks/sync_los.py`, `sync_dms.py`. FE admin: `pages/applications/index.tsx`, `ApplicationTable.tsx`, `ProcessApplicationModal.tsx` | Đồng bộ LOS → bảng `credit_applications` (`ONBOARDED`). Bấm **Xử lý** → khóa dòng hồ sơ `with_for_update` (2 admin bấm cùng lúc → 409) → tạo Workspace `CREATED` → gắn `source_documents` → đẩy job `SyncDmsPayload` sang ARQ → tải file DMS về MinIO → OCR/index → `READY`. Trạng thái `CREATED → READY → CLOSED`; chuyên viên **chỉ vào được khi `READY`** (`assert_access`). | LOS cron 15 phút, DMS cron 15 phút (chỉ chạy nếu `worker_enable_sync_cron`; `.env` = **false**) |
| **FR-5.2** Phân công / hủy | `credit_controller` (`PUT/DELETE /applications/{id}/assignment`), `credit_service.update_application_assignment`, `workspace_service.assign_analyst`; model `workspace_assignment.py`; `workspace_repository.list_assigned_to_analyst` | Mỗi hồ sơ **1 chuyên viên ASSIGNED**; đổi người → bản cũ thành `REVOKED` + `unassigned_at` (giữ lịch sử, không xóa). Khóa dòng workspace chống race. Chỉ nhận user `ANALYST` đang hoạt động. | – |
| **FR-5.3** Đóng hồ sơ | `credit_service.close_application`, `POST /applications/{id}/close`, `deps.require_workspace_access` | `CLOSED` cho cả application và workspace. `assert_access` **chặn mọi API ghi/hỏi** với workspace đóng (403); chỉ API đọc của trang thẩm định dùng `allow_closed=True`. Không xóa dữ liệu nào → nhật ký vẫn còn. | – |

---

## G6. Kho văn bản quy định

| Mã | File / hàm | Tư duy & cách cài đặt | Giá trị thực |
|---|---|---|---|
| **FR-6.1** | BE: `modules/knowledge/controllers/knowledge_controller.py` (CRUD `/documents`, `/versions`, `/categories`, `/search`), `services/knowledge_service.py` (`_validate_effective_range`), `repositories/knowledge_repository.py` (lọc `effective_date ≤ ref_date ≤ expiry_date` tại L198-203, L334-339), `models/knowledge.py`; tool `tools/search_knowledge.py`. FE admin: `pages/knowledge/index.tsx`, `UploadDocumentModal.tsx`, `EditDocumentModal.tsx` | Văn bản có **nhiều phiên bản** (`knowledge_document_versions`) mỗi bản có `effective_date`, `expiry_date` (CHECK `expiry ≥ effective` ở DB). Khi agent tra cứu, repository chỉ lấy bản **còn hiệu lực tại ngày tra** → bản hết hạn không lọt vào kết luận. “Ngưng hiệu lực” = đặt `expiry_date`. | `expiry NULL` = vô thời hạn |

---

## G7. Nhật ký kiểm toán

| Mã | File / hàm | Tư duy & cách cài đặt | Giá trị thực |
|---|---|---|---|
| **FR-7.1** | BE: `modules/audit/controllers/audit_controller.py` (`/external-queries`, `/summary`, `/export`, `/{id}`), `services/audit_service.py` (`list_logs`, `export_csv`, `export_xlsx`), dto `AuditLogFilter`; `external_query_service.record_query`. FE admin: `pages/audit/index.tsx`, `AuditFilterBar.tsx`, `AuditLogTable.tsx`, `AuditLogDetailDrawer.tsx`, `AuditExportModal.tsx` | Mọi lần gọi CIC/T24 (kể cả lỗi/timeout) đi qua `record_query` → bảng `external_query_records`, ràng buộc CHECK: **đúng một trong `user_id` hoặc `run_id`** (người hay agent). Lọc: thời gian, hệ thống, `actor_type` (USER/AGENT), người, workspace/tên công ty, trạng thái, `lookup_key`, `run_id`. Xuất CSV/XLSX. | limit 50/trang (≤ 200) |

> ⚠️ **Lưu ý trung thực:** nhật ký “mọi thao tác” hiện chủ yếu là **tra cứu nguồn ngoài (CIC/T24)**. Câu hỏi chat, tài liệu đã xem, feedback… được lưu ở `interaction_turns`, `investigation_runs`, `turn_metrics` (trang *Hiệu năng AI*), chưa gộp vào một màn nhật ký thống nhất.

---

## G8. Lưu & đánh giá câu trả lời

| Mã | File / hàm | Tư duy & cách cài đặt | Giá trị thực |
|---|---|---|---|
| **FR-8.1** | BE: `conversation_controller.py` (`PUT/DELETE …/turns/{id}/bookmark`, `…/feedback`, `GET /bookmarks`), `conversation_service.upsert_bookmark`, `upsert_feedback`; models `bookmark.py`, `feedback.py`; enum `RatingEnum` (GOOD/BAD), `FeedbackReason`; `audit/services/audit_service.get_feedback_summary`. FE: `BookmarkModal.tsx`, `FeedbackModal.tsx`; admin `FeedbackQualityPanel.tsx`, `FeedbackTab.tsx` | Bookmark theo (turn, user) để tìm lại. Feedback = GOOD/BAD + **lý do chuẩn hóa** + ghi chú; admin xem xu hướng & danh sách để cải thiện hệ thống. | 10 lý do (`WRONG_CITATION`, `HALLUCINATED_EVIDENCE`, `CALCULATION_ERROR`, …) |

---

## G9. Truy cập

| Mã | File / hàm | Tư duy & cách cài đặt | Giá trị thực |
|---|---|---|---|
| **FR-9.1** | `api/deps.py` (`get_current_user`, `require_admin`, `require_analyst`, `require_workspace_access`, `…_read_access`, `…_or_admin`); `identity/controllers/auth_controller.py` (`/login`, `/sso/microsoft`, `/me`, `/logout`, `/change-password`); `identity/services/auth_service.py`, `login_throttle.py`, `token_revocation.py`, `sso_service.py`; `workspace_service.assert_access`; FE `components/auth/ProtectedRoute.tsx` (cả 2 app), `stores/auth.store.ts` | JWT HS256. 2 vai trò **ADMIN / ANALYST**; admin không vào workspace thẩm định, analyst chỉ vào workspace **được giao (ASSIGNED) + READY + chưa đóng**. Logout đưa `jti` vào denylist Redis; đổi mật khẩu đặt mốc `valid_after`. Có SSO Microsoft (mặc định tắt). Hai app FE tách (admin-app / user-app). | JWT 60 phút; khóa 5 lần sai / 900 s |

---

## NFR — Yêu cầu phi chức năng

| Mã | Cách đáp ứng (file / hàm) | Giá trị thực | Đánh giá |
|---|---|---|---|
| **NFR-01** Tin cậy kết luận | `agent/parser.py` (loại `chunk_id` không có thật), `citation_reconcile.py`, `verifier.py`, `tools/calculate.py`; prompt “thiếu căn cứ thì `insufficient_evidence=true`”; `UNGROUNDED_ANSWER_NOTICE` | 1 retry khi trích dẫn bịa, 1 retry khi số không khớp | ✅ Có chốt kiểm bằng code, không chỉ prompt. Kiểm số **không** áp cho nguồn CIC/T24 (chỉ có `summary_quote` ngắn → đếm `unverifiable_sources`). |
| **NFR-02** Bảo mật | Chỉ đọc nguồn: `external/base_client.py` (`_READ_METHODS={GET,HEAD,OPTIONS}`, vi phạm → `ReadOnlyViolationError`; POST tra cứu qua `_read_only_post`). Quyền: `deps.py`. Đóng hồ sơ: `assert_access`. PII: `core/pii_redactor.py` (che CCCD, SĐT, email, tài khoản, JWT, secret; bật `pii_redaction_enabled=True`). Guard prod: `Settings._guard_prod`. Cô lập dữ liệu agent: `agent/safety.py`. Role DB tối thiểu: `db_roles.py` | – | ⚠️ **Dữ liệu không rời hạ tầng:** `.env` hiện gọi LLM qua **OpenRouter (cloud)** và DMS qua Cloudflare R2. Chỉ đạt yêu cầu khi triển khai LLM/embedding tự host (vLLM) — code đã hỗ trợ bằng đổi `LLM_BASE_URL`. |
| **NFR-03** Nhật ký chỉ thêm | Migration `alembic/versions/0002_triggers_audit_immutability.py`: hàm `forbid_modification()` + trigger `trg_eqr_append_only` chặn UPDATE/DELETE `external_query_records`. `db_roles.py`: role app chỉ `SELECT, INSERT` (`APPEND_ONLY_TABLES`), không DROP TRIGGER/TRUNCATE | 1 bảng append-only | ✅ Hai lớp (trigger + phân quyền). Chỉ áp cho bảng audit CIC/T24. |
| **NFR-04** Hiệu năng | Sự kiện `step` phát **trước** lần gọi LLM đầu (`loop.run`); giới hạn bước/thời gian/context → `_force_final_synthesis` tổng hợp trên bằng chứng đã có; đo: `audit/services/turn_metrics.py`, `performance_service.py` (p50/p95/p99, TTFT) + trang admin *Hiệu năng AI* | steps 8, tool 12, 120 s, 1 lần LLM ≤ 90 s | ✅ dừng an toàn. p95 ≤ 20 s & TTFT ≤ 2 s **được đo, không cưỡng chế bằng code** (tuỳ model/GPU). |
| **NFR-05** Khả dụng | `base_client.CircuitBreaker` (5 lỗi → mở 30 s → `CircuitOpenError`), retry 2 lần, `ExternalQueryService._record_failure`, `TerminationReason.EXTERNAL_SOURCE_ERROR`; tool trả lỗi cho LLM → LLM ghi “nguồn không truy cập được”; `api/health.py` (`/health`, `/ready` kiểm DB, Redis, storage, LLM, DMS, CIC, T24, LOS — timeout 3 s mỗi cái); `ping()` của từng client | `ready` chỉ **bắt buộc** DB + Redis + storage | ✅ |
| **NFR-06** Mở nguồn 1 thao tác | Citation lưu `page_number`, `bounding_boxes`, `external_query_record_id`; API `/documents/{cid}/pages/{n}/render`, `/ocr`; FE `EvidenceCitationPanel.tsx` (“Mở file gốc trang N”), `PhysicalDocumentViewer.tsx`, `ExternalRecordViewer.tsx` | presigned URL 900 s | ✅ |
| **NFR-07** Mở rộng | Nguồn ngoài: `external/interfaces.py` + `factory.py` (`pick(code, real_cls, mock_cls, url)`; `external_mode_<hệ thống>` đổi mock/real riêng từng nguồn). Tool: `tools/base_tool.BaseTool` + `build_default_tools`. Mô hình AI: `llm_gateway` OpenAI-compatible, đổi `LLM_BASE_URL/LLM_MODEL/EMBEDDING_*` trong `.env` | Embedding PHẢI 1024 chiều | ✅ Thêm tool/nguồn không đụng vòng lặp; riêng embedding bị ràng `vector(1024)`. |

---

## Điểm cần nhớ khi bảo vệ

1. **“maxstep”**: mặc định code là **6**, nhưng `.env` đặt **8** → số thực chạy là **8** (lượt chat). Trang thẩm định dùng ngân sách riêng **12**.
2. **Hai lớp chặn vòng lặp**: `max_steps/max_tool_calls` (chỉ tính tool tra cứu) và `timeout`; `calculate` có trần riêng 30. Chạm trần → **ép tổng hợp** thay vì báo lỗi.
3. **Không tin LLM**: số phải có trong nguồn hoặc kết quả `calculate`; `chunk_id` phải thật; sai → 1 lượt sửa → vẫn sai thì gắn cảnh báo.
4. **Điểm yếu thừa nhận được**: FR-1.3 phụ thuộc prompt; FR-7.1 mới phủ nguồn ngoài; NFR-02 “không rời hạ tầng” chưa đạt với cấu hình dev (OpenRouter); CIC/T24 hiện là **mock**.
