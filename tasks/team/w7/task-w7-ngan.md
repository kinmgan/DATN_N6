# Kế hoạch & Đặc tả Công việc Tuần 7 (Week 7 Task Specification)
**Phân hệ:** Điều phối Lượt Hỏi Đáp (`InteractionTurn`), Phân loại Ý định (`Intent Gate`) & Khung Vòng lặp Điều tra (`InvestigationRun` Step 0) — Nhánh `dev/ngan`  
**Căn cứ kiến trúc:** [`note-local/plan/agent loop/implementation-guide.md`](../../../note-local/plan/agent%20loop/implementation-guide.md) (Phương án B'': Shared-Prefix Gatekeeper + KV Cache)  
**Mục tiêu trọng tâm Tuần 7:** Không đi sâu vào thực thi các Tool tra cứu trong vòng lặp Agent (do hệ thống Tool & kết nối dữ liệu chưa sẵn sàng), mà tập trung hoàn thiện **toàn bộ đường ống phía trước và bao quanh `InvestigationRun`** để một lượt hỏi đáp chạy hợp pháp, mượt mà từ đầu đến cuối: **Gọi LLM thật $\rightarrow$ Phân loại Intent tại `InteractionTurn` $\rightarrow$ Kích hoạt `InvestigationRun` (dừng ở Bước 0 / Thinking 0 và in kết quả) $\rightarrow$ Ghi nhận Trace trên Langfuse $\rightarrow$ Phát luồng trạng thái SSE liên tục & Hỗ trợ nút Cancel toàn bộ Turn trên giao diện.**

---

## 1. Phạm vi Công việc & Ranh giới Tuần 7 (Scope & Boundaries)

### 1.1. Trong phạm vi (In-Scope)
1. **Cập nhật Schema & Enum nhỏ trong phạm vi Hội thoại / Điều tra:**
   - Bổ sung trạng thái `CANCELED` vào `TurnStatus` (`turn_status` trong PostgreSQL, `app/core/enums.py`, và `frontend/shared-types/enums.ts`) để biểu diễn lượt hỏi đáp bị chuyên viên bấm dừng (cả khi chưa tạo `Run` hoặc đang chạy `Run`).
   - *(Tuỳ chọn theo Implementation Guide)* Bổ sung `ANSWERED_FROM_CONTEXT` vào `TerminationReason` để phản ánh chính xác trường hợp dừng ngay ở Bước 0 mà chưa gọi Tool.
2. **Tầng Kết nối LLM thật & Shared-Prefix Prompt (`llm_gateway`):**
   - Hoàn thiện `OpenAICompatLLMGateway` / `LLMProviderAdapter` kết nối LLM thật (`Qwen3-14B` qua OpenRouter ở môi trường Dev và tương thích vLLM khi Demo).
   - Xây dựng `SharedPrefixPrompt`: Dùng chung phần đầu (`system prompt` + `history N lượt gần nhất` + `user_query` + `tools schema`) giữa bước phân loại Intent (Call 1) và bước 0 của Agent Loop (Call 2) để sẵn sàng tận dụng Prefix KV Cache.
3. **Xử lý `InteractionTurn` & Tầng `IntentGateService` (Call 1):**
   - Việc phân loại ý định (Intent) thuộc về vòng đời của `InteractionTurn` trước khi quyết định có mở phiên điều tra hay không.
   - Call 1 chỉ trả ra nhãn Enum thuộc `INVESTIGATE | CHITCHAT | OUT_OF_SCOPE` với `enable_thinking = False` (kèm kiểm tra ngưỡng `logprobs` theo nguyên tắc **fail-open**: không chắc chắn thì mặc định đưa vào `INVESTIGATE`), có cờ cấu hình `ENABLE_INTENT_GATE`.
   - Rẽ nhánh kết quả sau khi có nhãn Enum:
     - `OUT_OF_SCOPE`: **Trả về thông báo từ chối chuẩn hóa (Deterministic từ code, không gọi thêm LLM)**, cập nhật `Turn.status = OUT_OF_SCOPE`, **không tạo `InvestigationRun`** (`investigation_run_id = NULL`).
     - `CHITCHAT`: **Gọi LLM Call 2 trực tiếp tại `InteractionTurn` (`self.llm.stream` với `SharedPrefixPrompt` và `enable_thinking = False`)** để LLM phản hồi giao tiếp/hướng dẫn tự nhiên theo ngữ cảnh (ghi nhận dưới Span `chitchat_response`), cập nhật `Turn.status = COMPLETED`, **không tạo `InvestigationRun`** (`investigation_run_id = NULL`).
     - `INVESTIGATE`: Chuyển sang khởi tạo và kích hoạt `InvestigationRun`.
4. **Kích hoạt `InvestigationRun` & Vòng lặp Agent cơ bản dừng ở Bước 0 (Call 2):**
   - Chỉ khi `Intent == INVESTIGATE`, khởi tạo `InvestigationRun (status = RUNNING)` và gán `turn.investigation_run_id = run.run_id` trong cùng transaction.
   - Thực thi `AgentLoop.run(state)` ở mức cơ bản (Bước 0 / Thinking 0): Gọi LLM thật với `SharedPrefixPrompt` (không thực thi Tool thật vì các Tool chưa sẵn sàng), nhận phản hồi/suy luận bước 0 từ LLM và phát token ra màn hình, sau đó **chủ động dừng vòng lặp ngay tại Bước 0**.
   - Kết thúc hợp lệ: Cập nhật `InvestigationRun` (`status = COMPLETED`, `iteration_steps = 1`, `termination_reason`, `completed_at`) và đồng bộ về `InteractionTurn` (`final_answer`, `status = COMPLETED`).
5. **Quan sát & Lưu vết trên Langfuse (`observability`):**
   - Mỗi `InteractionTurn` khởi tạo **1 Trace duy nhất** trên Langfuse với `trace_id = str(turn_id)`.
   - Cả 2 giai đoạn đều gắn vào cùng Trace này qua 2 nhánh Span tách biệt:
     - Span `intent_gate`: Ghi nhận input, nhãn phân loại (`INVESTIGATE` / `CHITCHAT` / `OUT_OF_SCOPE`), xác suất `logprob`, latency và token usage.
     - Span `agent_loop`: Chỉ xuất hiện khi đi vào nhánh `INVESTIGATE` (kèm `run_id`), ghi nhận lời gọi LLM ở Bước 0 (TTFT, latency, output, `termination_reason`).
6. **Luồng Streaming Trạng thái Liên tục (SSE) & Nút Hủy (Cancel Turn) trên Giao diện (`frontend/user-app`):**
   - Thay thế lời gọi REST chờ đồng bộ (gây cảm giác đứng màn hình khi gọi LLM thật) bằng luồng **Server-Sent Events (SSE)** phát trạng thái thời gian thực.
   - Thanh trạng thái trên UI chuyển tiếp mượt mà qua từng chặng: *Đang tiếp nhận câu hỏi $\rightarrow$ Đang phân tích ý định & điều hướng $\rightarrow$ Đang khởi tạo phiên điều tra $\rightarrow$ Bước 0: Đang suy luận với mô hình AI $\rightarrow$ Đang tổng hợp câu trả lời (streaming token)*.
   - Bổ sung **nút Dừng / Hủy (Cancel)** ngay trên khung chat và thanh trạng thái để chuyên viên có thể dừng toàn bộ Turn bất kỳ lúc nào (ngắt kết nối SSE / gửi tín hiệu hủy, cập nhật `Turn.status = CANCELED` và `Run.status = CANCELED` nếu `Run` đã được tạo).

### 1.2. Ngoài phạm vi Tuần 7 (Out-of-Scope)
- **Không thực thi Tool thật trong Agent Loop:** Chưa gọi RAG retrieval (`knowledge`), chưa gọi các connector nguồn ngoài (`DMS`, `CIC`, `T24`, `LOS`) và chưa trích xuất `Evidence` / `Citation` vào DB trong tuần 7.
- **Không đi sâu vào vòng lặp đa bước ($step \ge 1$):** Vòng lặp dừng ngay sau lần gọi LLM ở Bước 0 (Thinking 0) để chứng minh đường ống `Turn` $\rightarrow$ `Intent` $\rightarrow$ `Run` hoạt động trơn tru.
- **Không can thiệp phân hệ Admin Portal (`frontend/admin-app`, `credit`, `identity/users`).**

---

## 2. Thiết kế Luồng Xử lý & Máy Trạng thái (End-to-End Architecture)

### 2.1. Sơ đồ Luồng Xử lý Lượt Hỏi Đáp (Turn & Run Pipeline)

```mermaid
flowchart TD
    A["Chuyên viên gửi câu hỏi (UI)"] --> B["Tạo InteractionTurn (status = PROCESSING)<br/>Khởi tạo Langfuse Trace (trace_id = turn_id)"]
    B --> C["SSE Event: turn_started / intent_routing<br/>(UI: 'Đang phân tích ý định & điều hướng...')"]
    C --> D["Call 1: IntentGateService (Span: intent_gate)<br/>Shared Prefix + Chỉ dẫn phân loại | enable_thinking=False"]
    
    D -- "OUT_OF_SCOPE" --> E["Phản hồi từ chối cố định (Deterministic - 0 thêm call LLM)<br/>Turn.status = OUT_OF_SCOPE | Run = NULL"]
    D -- "CHITCHAT" --> F["Call 2 trên InteractionTurn (Span: chitchat_response)<br/>LLM stream trả lời giao tiếp (SharedPrefix, enable_thinking=False)<br/>Turn.status = COMPLETED | Run = NULL"]
    D -- "INVESTIGATE (hoặc fail-open)" --> G["Tạo InvestigationRun (status = RUNNING)<br/>Gán turn.investigation_run_id = run.run_id"]
    
    G --> H["SSE Event: run_started<br/>(UI: 'Đã mở phiên điều tra - Đang chuẩn bị ngữ cảnh...')"]
    H --> I["Call 2: AgentLoop Bước 0 (Span: agent_loop)<br/>SSE Event: step (step=0, 'Đang suy luận bước 0...')"]
    I --> J["Nhận phản hồi LLM Bước 0 & Stream Token (SSE: token)<br/>Tạm dừng ngay sau Bước 0 (không chạy Tool)"]
    J --> K["Chốt InvestigationRun (COMPLETED, steps=1)<br/>Đồng bộ InteractionTurn (COMPLETED, final_answer)"]
    
    E --> L["SSE Event: final -> Hoàn tất trên UI"]
    F --> L
    K --> L

    C -. "User bấm Cancel" .-> M["Hủy tại bước Intent:<br/>Turn.status = CANCELED | Run = NULL"]
    I -. "User bấm Cancel" .-> N["Hủy trong lúc chạy Run:<br/>Turn.status = CANCELED | Run.status = CANCELED<br/>termination_reason = USER_ABORTED"]
```

### 2.2. Bảng Quy ước Đồng bộ Trạng thái `InteractionTurn` & `InvestigationRun`

| Kịch bản xử lý | Nhãn Intent | `InteractionTurn.status` | `InvestigationRun` | `Run.status` | `Run.termination_reason` | Ghi nhận Langfuse Trace (`trace_id = turn_id`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| Câu hỏi ngoài phạm vi nghiệp vụ | `OUT_OF_SCOPE` | `OUT_OF_SCOPE` | `NULL` | — | — | Trace gồm `intent_gate` (1 LLM call, trả lời deterministic) |
| Chào hỏi / Xã giao hợp lệ | `CHITCHAT` | `COMPLETED` | `NULL` | — | — | Trace gồm `intent_gate` + `chitchat_response` (2 LLM calls, Run = NULL) |
| Đi vào điều tra & dừng sau Bước 0 | `INVESTIGATE` | `COMPLETED` | Khởi tạo `run_id` | `COMPLETED` | `GOAL_REACHED` (hoặc `ANSWERED_FROM_CONTEXT`) | Trace gồm `intent_gate` + `agent_loop` (2 LLM calls, có Run) |
| Người dùng bấm Cancel ở bước Intent | *(Đang chạy)* | `CANCELED` | `NULL` | — | — | Trace đánh dấu `CANCELED` tại `intent_gate` |
| Người dùng bấm Cancel khi đang chạy Run | `INVESTIGATE` | `CANCELED` | Đã có `run_id` | `CANCELED` | `USER_ABORTED` | Trace đánh dấu `CANCELED` tại `agent_loop` |
| Lỗi kết nối LLM / Hệ thống | Bất kỳ | `FAILED` | `NULL` hoặc đã tạo | `FAILED` (nếu có) | `SYSTEM_CRASH` | Trace ghi nhận lỗi exception |

---

## 3. Chi tiết Các Hạng mục Triển khai Backend (`backend/app`)

### 3.1. Cập nhật Enum & Database Migration
- **Files:**
  - `backend/app/core/enums.py`
  - `backend/alembic/versions/<new_migration>_add_canceled_to_turn_status.py` (và đồng bộ `docs/schema.sql`)
- **Nội dung:**
  - Thêm `CANCELED = "CANCELED"` vào `class TurnStatus(_StrEnum)`.
  - Thêm `ANSWERED_FROM_CONTEXT = "ANSWERED_FROM_CONTEXT"` (nếu dùng) vào `class TerminationReason(_StrEnum)`.
  - Viết migration Alembic `ALTER TYPE turn_status ADD VALUE IF NOT EXISTS 'CANCELED';`.

### 3.2. Nâng cấp `LLMGateway` & Xây dựng `SharedPrefixPrompt`
- **Files:**
  - `backend/app/core/config.py`: Bổ sung các biến cấu hình cho Intent Gate (`enable_intent_gate: bool = True`, `intent_confidence_threshold: float = 0.75`).
  - `backend/app/infrastructure/llm_gateway/client.py` & `types.py`:
    - Hỗ trợ truyền `extra_body` linh hoạt để tắt/bật thinking (`chat_template_kwargs: {"enable_thinking": False}` ở Call 1 và bật ở Call 2).
    - Hỗ trợ lấy `logprobs` / `top_logprobs` và cấu hình ép nhãn (`response_format` / `guided_choice` / `structured_outputs` tùy adapter OpenRouter hay vLLM).
    - Hỗ trợ truyền ngữ cảnh Langfuse (`trace_id`, `parent_observation_id`, `name`) vào lời gọi OpenAI SDK để tự động gắn generation vào đúng Span.
  - `backend/app/modules/investigation/agent/prompts.py`:
    - Định nghĩa `SYSTEM_PROMPT` chuẩn của Chuyên viên Thẩm định Tín dụng AI.
    - Viết hàm `build_shared_prefix_messages(system_prompt, history_turns, user_query)` để tạo danh sách `base_messages` đồng nhất giữa Gatekeeper và Agent Loop.

### 3.3. Triển khai `IntentGateService` thuộc `InteractionTurn`
- **Files:**
  - `backend/app/modules/conversation/services/intent_gate_service.py` *(Tạo mới)*
- **Nội dung:**
  - Nhận `base_messages` từ `SharedPrefixPrompt` và nối thêm chỉ dẫn phân loại ngắn ở cuối.
  - Gọi LLM (Call 1) bên trong Span `intent_gate` của Langfuse Trace (`trace_id = str(turn_id)`).
  - Phân tích kết quả trả về (`INVESTIGATE` | `CHITCHAT` | `OUT_OF_SCOPE`) cùng điểm tin cậy từ `logprobs`:
    - Nếu xác suất của `OUT_OF_SCOPE` hoặc `CHITCHAT` thấp hơn `intent_confidence_threshold` hoặc lỗi parse $\rightarrow$ **Fail-open về `INVESTIGATE`**.
    - Nếu `ENABLE_INTENT_GATE = False` $\rightarrow$ Bỏ qua Call 1, trả về thẳng `INVESTIGATE`.

### 3.4. Điều phối `InteractionTurn` $\rightarrow$ `InvestigationRun` (Bước 0) & SSE Stream
- **Files:**
  - `backend/app/modules/conversation/services/conversation_service.py`
  - `backend/app/modules/investigation/services/investigation_service.py`
  - `backend/app/modules/investigation/agent/loop.py`
  - `backend/app/modules/conversation/controllers/conversation_controller.py` (hoặc `investigation_controller.py`)
- **Nội dung:**
  1. **Khởi tạo Turn & Trace:**
     - Tạo bản ghi `InteractionTurn` với `status = TurnStatus.PROCESSING`.
     - Khởi tạo Langfuse Trace với `id = str(turn.turn_id)`, `session_id = str(thread_id)`, `user_id = str(user_id)`.
     - Phát sự kiện SSE `turn_started` (kèm `turn_id`, `thread_id`) và `status` (`phase = "intent_routing"`, `message = "Đang phân tích ý định câu hỏi và điều hướng..."`).
  2. **Thực thi Intent Gate & Rẽ nhánh `OUT_OF_SCOPE` / `CHITCHAT`:**
     - Chạy `IntentGateService.classify(...)` dưới Span `intent_gate` (chỉ trả về nhãn Enum `INVESTIGATE | CHITCHAT | OUT_OF_SCOPE` + `confidence`).
     - Phát sự kiện SSE `intent_decided` (kèm `intent`, `confidence`).
     - **Nếu `OUT_OF_SCOPE`:** Trả câu từ chối cố định từ hằng số code (Deterministic, **không gọi thêm LLM**), phát qua SSE `token` / `final`, cập nhật `InteractionTurn(status = TurnStatus.OUT_OF_SCOPE, investigation_run_id = None)` và kết thúc stream.
     - **Nếu `CHITCHAT`:** Gọi **LLM Call 2 trực tiếp tại `ConversationService`** (`self.llm.stream(base_messages, enable_thinking=False)`) dưới Span `chitchat_response` — dùng lại đúng `SharedPrefixPrompt` để LLM stream câu trả lời giao tiếp/hướng dẫn tự nhiên qua SSE `token`, cập nhật `InteractionTurn(status = TurnStatus.COMPLETED, investigation_run_id = None)` và kết thúc stream (không tạo `InvestigationRun`).
  3. **Khởi tạo `InvestigationRun` & Chạy Bước 0 (`AgentLoop`):**
     - Khi `intent == INVESTIGATE`: Mở `session_scope()` tạo `InvestigationRun(status=RunStatus.RUNNING)` và gán `turn.investigation_run_id = run.run_id` trong cùng một transaction.
     - Phát sự kiện SSE `run_started` (`run_id`, `message = "Đã khởi tạo phiên điều tra. Đang chuẩn bị dữ liệu..."`).
     - Trong `AgentLoop.run(state)` (gắn với Span `agent_loop`):
       - Phát sự kiện SSE `step` (`step = 0`, `phase = "thinking"`, `message = "Bước 0: Đang suy luận với mô hình ngôn ngữ lớn (LLM)..."`).
       - Gọi `self.llm.stream(...)` (hoặc `self.llm.chat(...)`) với đúng `base_messages` từ `SharedPrefixPrompt`.
       - Phát liên tục các sự kiện SSE `token` (hoặc `thinking_token` + `token`) để giao diện hiển thị chữ chạy trực tiếp.
       - **Chốt chặn Tuần 7:** Ngay sau khi LLM hoàn tất phản hồi ở Bước 0 (kể cả khi LLM có ý định đề xuất hướng tra cứu), không gọi xuống tầng thực thi Tool mà dừng vòng lặp tại `step = 0`, gán `state.termination = TerminationReason.GOAL_REACHED` (hoặc `ANSWERED_FROM_CONTEXT`) và phát sự kiện `final`.
  4. **Xử lý Hủy Lượt Hỏi Đáp (Cancel Turn):**
     - Hỗ trợ 2 cơ chế bổ trợ nhau:
       - **Ngắt kết nối SSE (`asyncio.CancelledError`):** Khi Frontend gọi `AbortController.abort()`, generator trên Backend bắt `asyncio.CancelledError` trong khối `except / finally`, tự động chuyển trạng thái `InteractionTurn` sang `TurnStatus.CANCELED` và (nếu đã có `run_id`) chuyển `InvestigationRun` sang `RunStatus.CANCELED` kèm `TerminationReason.USER_ABORTED`.
       - **Endpoint chủ động hủy (`POST /api/v1/workspaces/{workspace_id}/threads/{thread_id}/turns/{turn_id}/cancel`):** Đảm bảo trong mọi điều kiện mạng/proxy, client có thể gọi xác nhận hủy Turn và đồng bộ trạng thái CSDL tức thì.

---

## 4. Chi tiết Triển khai Giao diện & Trải nghiệm Chuyên viên (`frontend/user-app`)

### 4.1. Chuẩn hóa Types dùng chung (`frontend/shared-types`)
- **Files:**
  - `frontend/shared-types/enums.ts`: Thêm `'CANCELED'` vào `TurnStatus`, thêm `'ANSWERED_FROM_CONTEXT'` vào `TerminationReason`.
  - `frontend/shared-types/conversation.ts`: Định nghĩa các kiểu sự kiện SSE (`TurnSseEvent`: `turn_started`, `status`, `intent_decided`, `run_started`, `step`, `token`, `final`, `canceled`, `error`).

### 4.2. Tích hợp SSE Streaming & AbortController tại Service và Store
- **Files:**
  - `frontend/user-app/src/services/conversation.service.ts`
  - `frontend/user-app/src/stores/conversation.store.ts`
- **Nội dung:**
  - Viết hàm `streamTurn(...)` sử dụng `fetch` + `ReadableStream` (`TextDecoder`) có gắn `Authorization: Bearer <token>` và nhận `AbortSignal` từ `AbortController`.
  - Cập nhật `useConversationStore`:
    - Quản lý trạng thái tiến trình trực tiếp (`streamingState`):
      - `activeTurnId: string | null`
      - `activeRunId: string | null`
      - `currentPhase: 'idle' | 'receiving' | 'intent_routing' | 'run_starting' | 'thinking_step_0' | 'streaming_answer' | 'canceling'`
      - `statusMessage: string | null` (Ví dụ: *"Đang điều hướng ý định câu hỏi..."* $\rightarrow$ *"Đang khởi tạo phiên điều tra..."* $\rightarrow$ *"Bước 0: Đang suy luận với LLM..."*)
      - `streamingContent: string` (Nội dung câu trả lời đang stream theo thời gian thực)
      - `abortController: AbortController | null`
    - Action `cancelActiveTurn()`: Kích hoạt `abortController.abort()`, gọi API cancel (nếu đã có `turn_id`), và cập nhật ngay bong bóng hội thoại trên màn hình sang trạng thái **"Đã hủy theo yêu cầu"** (`CANCELED`).
    - Hỗ trợ mượt mà cả khi tạo Thread mới từ màn hình Workspace Overview (`/workspaces/:workspaceId`): Tạo Thread $\rightarrow$ chuyển ngay sang màn hình Thread Detail (`/workspaces/:workspaceId/threads/:threadId`) và kích hoạt luồng SSE cho câu hỏi đầu tiên để người dùng thấy thanh trạng thái chạy trực tiếp thay vì chờ trắng màn hình.

### 4.3. Nâng cấp Giao diện Hội thoại (`TurnMessageList`, `ChatPromptBox`, `ThreadDetailPage`)
- **Files:**
  - `frontend/user-app/src/components/conversation/TurnMessageList.tsx`
  - `frontend/user-app/src/components/workspace/ChatPromptBox.tsx`
  - `frontend/user-app/src/pages/workspaces/thread.tsx`
- **Nội dung:**
  - **Thanh Trạng thái Tiến trình Động (Dynamic Progress Stepper / Status Pill):**
    - Bên trong bong bóng phản hồi của Trợ lý AI khi đang xử lý, hiển thị thanh trạng thái trực quan có hiệu ứng chuyển bước rõ ràng theo sự kiện SSE gửi về (không để màn hình đứng im hay chỉ hiện 1 câu tĩnh):
      1. 🧭 *Đang phân tích ý định & điều hướng câu hỏi (`InteractionTurn`)...*
      2. 🔍 *Đã chuyển sang nhánh điều tra — Đang khởi tạo `InvestigationRun`...*
      3. 🧠 *Bước 0 (Thinking): Đang gọi mô hình LLM phân tích yêu cầu...*
      4. ✍️ *Đang xuất phản hồi từ mô hình...*
  - **Hiển thị Huy hiệu Thực tế (Bỏ nhãn "Mô phỏng" cứng của Tuần 6):**
    - Hiển thị trạng thái thực tế của lượt trả lời: có gắn `run_id` (Điều tra) hay trả lời nhanh (Giao tiếp / Ngoài phạm vi), và hiển thị rõ huy hiệu `Đã hủy` (`CANCELED`) khi người dùng bấm dừng.
  - **Nút Dừng / Cancel trực quan:**
    - Trên `ChatPromptBox` (và/hoặc cạnh thanh trạng thái đang chạy), khi `isSendingTurn === true`, chuyển nút **Gửi** thành nút **Dừng phản hồi (Stop / Cancel)** màu cảnh báo rõ ràng để chuyên viên có thể ngắt toàn bộ Turn ngay lập tức.

---

## 5. Danh sách File Dự kiến Tạo mới / Chỉnh sửa (File Inventory)

### 5.1. Backend (`backend/`)
1. `backend/app/core/enums.py` *(Chỉnh sửa — thêm `TurnStatus.CANCELED`)*
2. `backend/app/core/config.py` *(Chỉnh sửa — thêm cấu hình `enable_intent_gate`, `intent_confidence_threshold`)*
3. `backend/alembic/versions/<revision>_add_canceled_to_turn_status.py` *(Tạo mới — migration thêm `CANCELED` vào enum `turn_status`)*
4. `backend/app/infrastructure/llm_gateway/client.py` & `types.py` *(Chỉnh sửa — hỗ trợ `enable_thinking`, `logprobs`/structured output cho Gatekeeper và truyền Langfuse observation context)*
5. `backend/app/infrastructure/observability/telemetry.py` *(Chỉnh sửa — hỗ trợ helper tạo Span `intent_gate` và `agent_loop` dưới cùng Trace `turn_id`)*
6. `backend/app/modules/investigation/agent/prompts.py` *(Chỉnh sửa — định nghĩa `SYSTEM_PROMPT` và `build_shared_prefix_messages`)*
7. `backend/app/modules/conversation/services/intent_gate_service.py` *(Tạo mới — dịch vụ phân loại Intent Call 1 với fail-open)*
8. `backend/app/modules/investigation/agent/loop.py` *(Chỉnh sửa — triển khai Bước 0 gọi LLM thật, phát sự kiện SSE và dừng ngay sau Bước 0)*
9. `backend/app/modules/investigation/services/investigation_service.py` *(Chỉnh sửa — phối hợp vòng đời `InvestigationRun` cùng `InteractionTurn`, xử lý `CANCELED` và Langfuse span)*
10. `backend/app/modules/conversation/services/conversation_service.py` *(Chỉnh sửa — orchestrator cho Turn: Intent Gate $\rightarrow$ Run $\rightarrow$ Cancel)*
11. `backend/app/modules/conversation/controllers/conversation_controller.py` *(Chỉnh sửa — endpoint SSE stream cho Turn và endpoint Cancel Turn)*
12. `backend/tests/unit/test_conversation.py` & `backend/tests/integration/test_api.py` *(Chỉnh sửa/Bổ sung — unit test và integration test với `FakeLLMGateway` cho các nhánh `OUT_OF_SCOPE`, `CHITCHAT`, `INVESTIGATE` Bước 0 và `CANCELED`)*

### 5.2. Frontend (`frontend/`)
1. `frontend/shared-types/enums.ts` & `frontend/shared-types/conversation.ts` *(Chỉnh sửa — đồng bộ `TurnStatus.CANCELED` và kiểu dữ liệu SSE Event)*
2. `frontend/user-app/src/services/conversation.service.ts` *(Chỉnh sửa — bổ sung `streamTurn` qua SSE và `cancelTurn`)*
3. `frontend/user-app/src/stores/conversation.store.ts` *(Chỉnh sửa — quản lý tiến trình trạng thái SSE liên tục và `AbortController` để Cancel Turn)*
4. `frontend/user-app/src/components/workspace/ChatPromptBox.tsx` *(Chỉnh sửa — tích hợp nút Cancel / Dừng xử lý khi Turn đang chạy)*
5. `frontend/user-app/src/components/conversation/TurnMessageList.tsx` *(Chỉnh sửa — hiển thị thanh trạng thái chuyển bước theo thời gian thực, streaming nội dung và trạng thái `CANCELED`)*
6. `frontend/user-app/src/pages/workspaces/thread.tsx` & `workspace.tsx` *(Chỉnh sửa — kết nối luồng gửi câu hỏi SSE và nút Cancel)*

---

## 6. Tiêu chí Nghiệm thu & Kịch bản Demo Tuần 7 (Acceptance Criteria)

1. **Kịch bản 1 — Câu hỏi Ngoài phạm vi (`OUT_OF_SCOPE`) hoặc Xã giao (`CHITCHAT`):**
   - Gửi câu hỏi ngoài nghiệp vụ thẩm định tín dụng $\rightarrow$ Thanh trạng thái hiển thị *"Đang phân tích ý định & điều hướng..."* $\rightarrow$ Trả về thông báo từ chối chuẩn, `Turn.status = OUT_OF_SCOPE`, kiểm tra DB thấy `investigation_run_id = NULL`, kiểm tra Langfuse thấy Trace (`turn_id`) chỉ có Span `intent_gate`.
2. **Kịch bản 2 — Câu hỏi Thẩm định đi vào nhánh Điều tra (`INVESTIGATE` - Dừng ở Bước 0):**
   - Gửi câu hỏi nghiệp vụ thẩm định $\rightarrow$ Thanh trạng thái trên UI nhảy liên tục qua các bước: *Đang điều hướng ý định* $\rightarrow$ *Đang khởi tạo phiên điều tra (`InvestigationRun`)* $\rightarrow$ *Bước 0: Đang suy luận với mô hình LLM* $\rightarrow$ Nội dung từ LLM thật hiển thị ra màn hình và dừng lại hợp lệ (không gọi Tool).
   - Kiểm tra DB: `InteractionTurn.status = COMPLETED`, `investigation_run_id` khác `NULL`; bản ghi `InvestigationRun` tương ứng có `status = COMPLETED`, `iteration_steps = 1`.
   - Kiểm tra Langfuse: Trace (`trace_id = turn_id`) ghi nhận đầy đủ cả 2 Span `intent_gate` và `agent_loop`.
3. **Kịch bản 3 — Bấm nút Cancel giữa chừng:**
   - Khi đang ở bước điều hướng Intent hoặc đang chờ LLM suy luận ở Bước 0, chuyên viên bấm nút **Dừng / Cancel**:
     - Giao diện dừng ngay lập tức, không bị treo.
     - Trạng thái lượt hỏi đáp chuyển thành `CANCELED` (và `InvestigationRun.status = CANCELED`, `termination_reason = USER_ABORTED` nếu Run đã được tạo).
4. **Chất lượng Mã nguồn:**
   - Backend vượt qua `ruff check app tests` và `pytest`.
   - Frontend vượt qua `npm run lint` và `npm run build` với strict TypeScript.

