# BỐI CẢNH THIẾT KẾ HỆ THỐNG (SYSTEM DESIGN & ARCHITECTURE CONTEXT)

> **Tài liệu nguồn:** `Lấy yêu cầu, Phân tích và Thiết kế_N6.docx`  
> **Đề tài:** Xây dựng hệ thống hỗ trợ xác minh thông tin trong thẩm định hồ sơ vay doanh nghiệp sử dụng mô hình ngôn ngữ lớn (LLM).  
> **Mục đích tài liệu:** Cung cấp bức tranh toàn cảnh, các quy tắc nghiệp vụ, luồng xử lý, kiến trúc phân tầng, trạng thái vòng đời và các quyết định kỹ thuật cốt lõi đã thống nhất để làm nguyên liệu đầu vào (context) cho AI Agent và đội ngũ phát triển.

---

## 1. Tổng quan & Phạm vi Hệ thống

### 1.1. Mục tiêu cốt lõi
* **Hỗ trợ chuyên viên thẩm định tín dụng (Credit Analyst):** Tự động hóa việc tiếp nhận yêu cầu xác minh, lập kế hoạch điều tra, trích xuất thông tin, đối chiếu chéo dữ liệu từ hồ sơ vay và các hệ thống ngân hàng, tổng hợp lập luận kèm **bằng chứng và trích dẫn nguồn (citations)** chính xác.
* **Tra cứu tập trung:** Cung cấp một giao diện duy nhất để chuyên viên truy cập trực tiếp vào các kho tài liệu và hệ thống lõi/tín dụng được phân quyền.
* **Nguyên tắc ranh giới (Guardrails):** Hệ thống **chỉ đóng vai trò hỗ trợ**, không thay thế nhận định chuyên môn, không tự động tạo tờ trình thẩm định cuối cùng, không ra quyết định cấp tín dụng/phê duyệt khoản vay, và **tuyệt đối không tự suy diễn (hallucinate)** khi tài liệu nguồn không đủ căn cứ.

### 1.2. Các Tác nhân (Actors) & Hệ thống bên ngoài
| Tác nhân / Hệ thống | Vai trò | Trách nhiệm & Tương tác |
| :--- | :--- | :--- |
| **Admin** | Quản trị viên hệ thống | Quản lý danh sách hồ sơ vay từ LOS, khởi tạo/đóng Workspace, phân công/thu hồi quyền của Analyst, quản trị kho tri thức chung (Knowledge Base) và giám sát nhật ký kiểm toán (Audit Logs). |
| **Credit Analyst** | Chuyên viên thẩm định | Làm việc trong Workspace được gán; đặt câu hỏi xác minh cho AI Agent; kiểm tra trích dẫn nguồn; tra cứu trực tiếp CIC/T24/DMS; đánh dấu (Bookmark) và đánh giá (Feedback) câu trả lời. |
| **LOS** | Hệ thống khởi tạo khoản vay | Nguồn đẩy tự động thông tin hồ sơ vay (`CreditApplication`) và danh sách tệp đính kèm vào hệ thống khi hồ sơ onboard thành công. |
| **DMS** | Hệ thống quản lý tài liệu | Kho lưu trữ tài liệu gốc của hồ sơ vay (BCTC, ĐKKD, Nghị quyết, Hợp đồng...). Hệ thống chỉ có quyền **đọc (Read-only)**. |
| **T24** | Hệ thống ngân hàng lõi | Cung cấp dữ liệu tài khoản, lịch sử giao dịch và dư nợ nội bộ của doanh nghiệp tại ngân hàng. Quyền **chỉ đọc**. |
| **CIC** | Trung tâm Thông tin Tín dụng | Cung cấp lịch sử quan hệ tín dụng, dư nợ và nhóm nợ của doanh nghiệp tại các tổ chức tín dụng. Quyền **chỉ đọc**. |

---

## 2. Yêu cầu Chức năng (Use Cases) & Quy tắc Nghiệp vụ

### 2.1. Danh sách Use Case chuẩn hóa
* **UC-00 (Log In):** Xác thực tài khoản và điều hướng giao diện/phân quyền theo 2 vai trò: `ADMIN` và `ANALYST`.
* **UC-01 (Manage Loan Applications - Admin):** Xem danh sách hồ sơ `ONBOARDED` từ LOS. Admin bấm **Xử lý** để khởi tạo `Workspace` gắn với `application_id` (chuyển hồ sơ sang `IN_PROCESSING`), hoặc bấm **Đóng hồ sơ** khi hoàn tất (chuyển sang `CLOSED`, khóa quyền truy cập của Analyst nhưng giữ nguyên toàn bộ dữ liệu và log).
* **UC-02 (Assign Analyst to Workspace - Admin):** Gán, thay đổi hoặc gỡ bỏ Analyst khỏi Workspace. Workspace chưa gán người sẽ không hiển thị trên màn hình của bất kỳ Analyst nào.
* **UC-03 (Manage Knowledge Base - Admin):** Thêm mới, cập nhật phiên bản, hoặc ngưng hiệu lực các văn bản pháp luật, quy định, quy trình (Luật TCTD, Thông tư NHNN...). **Quy tắc bất biến:** Không xóa vật lý tài liệu đã từng dùng làm căn cứ đối chiếu; mọi thay đổi phải lưu phiên bản (`KnowledgeDocumentVersion`) và ghi log kiểm toán.
* **UC-04 (View System Audit Logs - Admin):** Tra cứu toàn bộ lịch sử truy vấn hệ thống ngoài (`ExternalQueryRecord`) do người dùng hoặc AI Agent thực hiện, đảm bảo tính toàn vẹn (không cho phép chỉnh sửa log).
* **UC-05a (Query Direct Credit Information - Analyst):** Tra cứu trực tiếp CIC/T24 theo MST/mã khách hàng và khoảng thời gian. Bắt buộc kiểm tra quyền truy cập và ghi audit log trước khi hiển thị. Nếu định danh CIC không khớp MST, hệ thống gắn cờ cảnh báo chưa xác minh.
* **UC-05b (Search Documents in DMS - Analyst):** Tìm kiếm tài liệu bằng từ khóa và xem trực tiếp nội dung trong phạm vi quyền của Workspace.
* **UC-06 (Request Issue Verification - Analyst):** Chức năng cốt lõi. Analyst gửi câu hỏi vào hội thoại $\rightarrow$ Hệ thống kiểm tra phạm vi (Scope Check) $\rightarrow$ AI Agent lập kế hoạch điều tra, gọi công cụ truy vấn RAG (DMS, Knowledge Base) và API ngoài (CIC/T24) $\rightarrow$ Tổng hợp câu trả lời kèm bằng chứng (`Evidence`) và trích dẫn (`Citation`).
* **UC-07 (View Evidence Citations - Analyst):** Bấm vào mã trích dẫn trong câu trả lời để mở trình xem tài liệu gốc (tự động nhảy tới đúng số trang, highlight đoạn văn bản trích dẫn) hoặc xem payload bản ghi CIC/T24 tại thời điểm truy vấn.
* **UC-08 (Manage Saved Q&A - Analyst):** Đánh dấu (Bookmark) kèm ghi chú cho các lượt hỏi đáp quan trọng để tra cứu nhanh lại sau này.
* **UC-09 (Submit Answer Feedback - Analyst):** Đánh giá câu trả lời (`GOOD` / `BAD`). Nếu chọn `BAD`, bắt buộc chọn ít nhất một mã lỗi chuẩn hóa (VD: `WRONG_CITATION`, `HALLUCINATED_EVIDENCE`, `CALCULATION_ERROR`, `WRONG_SCOPE_AGGREGATION`...) và nhập nhận xét chi tiết.
* **UC-10 (Manage Workspaces and Conversations - Analyst):** Quản lý các luồng hội thoại (`ConversationThread`) bên trong từng Workspace được phân công (tạo mới, đổi tên, xem lại lịch sử).

### 2.2. Các Ràng buộc Phi chức năng & Guardrails bắt buộc
1. **Bảo mật & Chỉ đọc (Read-Only):** Agent và người dùng chỉ được phép **ĐỌC** dữ liệu từ DMS/CIC/T24/LOS. Mọi truy vấn đều phải đi qua kiểm tra quyền theo vai trò và Workspace đang mở.
2. **Độ tin cậy & Chống ảo giác (Anti-Hallucination):**
   * Mọi nhận định phải có `Citation` trỏ về `DocumentChunk` (kèm số trang, đoạn văn) hoặc `ExternalQueryRecord`.
   * Nếu thiếu dữ liệu/ngoài phạm vi, bắt buộc trả về trạng thái `OUT_OF_SCOPE` hoặc kết luận `INSUFFICIENT_EVIDENCE` ("Không đủ căn cứ"), không tự bịa số liệu.
   * Các phép tính định lượng (tỷ số tài chính, cộng trừ dư nợ) phải giao cho công cụ tính toán chuyên dụng, không để LLM tự nhẩm.
   * Dữ liệu lưu vết (`ExternalQueryRecord`, `Evidence`, `Citation`) là bất biến (append-only), không cho phép sửa/xóa sau khi ghi.
3. **Hiệu năng & Giới hạn an toàn (Budgeting):**
   * Thao tác thông thường: `p95 <= 3 giây`. Bắt đầu phản hồi tiến trình điều tra: `<= 2 giây`.
   * Vòng lặp điều tra của Agent phải có giới hạn số bước (`MAX_STEPS`) và thời gian (`TIMEOUT`). Khi chạm ngưỡng, hệ thống dừng an toàn và tổng hợp kết quả dựa trên những bằng chứng đã thu thập được.
4. **Khả năng chịu lỗi (Fault Tolerance):** Nếu một nguồn ngoài (VD: CIC) bị sập/timeout, Agent ghi nhận lỗi nguồn đó vào nhật ký, tiếp tục điều tra trên các nguồn khả dụng còn lại và báo cáo rõ nguồn bị gián đoạn trong câu trả lời cuối.

---

## 3. Kiến trúc Logic & Phân tầng Hệ thống

Hệ thống tuân thủ kiến trúc phân tầng lỏng (Relaxed Layered Architecture) kết hợp hướng tiếp cận Domain-Driven Design (DDD), chia thành 5 Package chính:

1. **View Layer (Frontend):**
   * `AdminUI`: Quản lý hồ sơ vay, phân công Workspace, quản trị Knowledge Base, xem Audit Logs.
   * `CreditAnalystUI`: Không gian làm việc hội thoại, khung chat điều tra, trình xem/highlight tài liệu PDF/Word, tra cứu trực tiếp CIC/T24/DMS, quản lý Bookmark & Feedback.
2. **Application Layer (Điều phối nghiệp vụ & Use Case Controllers):**
   * `Auth Service`: Xác thực, phân quyền phiên làm việc.
   * `Credit Service`: Quản lý vòng đời hồ sơ vay tiếp nhận từ LOS.
   * `Workspace Service`: Quản lý không gian làm việc và phân công chuyên viên.
   * `Knowledge Service`: Quản lý danh mục, phiên bản văn bản pháp lý/quy trình.
   * `Investigation Service` (`InteractionController`, `InteractionService`, `InvestigationRunService`): Điều phối luồng hội thoại, kiểm soát guardrail, quản lý vòng đời phiên điều tra của Agent.
   * `ExternalQuery Service`: Xử lý tra cứu trực tiếp và kiểm soát quyền truy cập nguồn ngoài.
3. **Domain Layer (Mô hình miền nghiệp vụ cốt lõi):**
   * `Identity`: `User`, `UserRole` (`ADMIN`, `ANALYST`).
   * `Credit`: `Company`, `CreditApplication` (`facilityType`, `hasCollateral`, `requestedAmount`, `loanTermMonths`...).
   * `Workspace`: `Workspace`, `WorkspaceAssignment` (`ASSIGNED`, `REVOKED`, `SUSPENDED`).
   * `Knowledge`: `KnowledgeCategory`, `KnowledgeDocument`, `KnowledgeDocumentVersion`, `SourceDocument`, `DocumentContent` (quản lý chống trùng lặp qua `contentHash` SHA-256), `DocumentChunk` (lưu text, vị trí trang, bounding boxes, vector embedding).
   * `ExternalQuery`: `ExternalSourceSystem`, `ExternalQueryRecord` (lưu `lookupKey`, khoảng thời gian, `responseResult` JSON, phân biệt người gọi là `User` hay `InvestigationRun`).
   * `Investigation`: `ConversationThread`, `InteractionTurn`, `InvestigationRun`, `Evidence` (`extractedContent`, `reasoningNotes`, `confidenceScore`), `Citation` (`quoteSnippet`), `CitationReference` (tham chiếu đa hình `{XOR}` tới `DocumentChunk` hoặc `ExternalQueryRecord`), `Bookmark`, `Feedback`.
4. **Infrastructure Layer (Dịch vụ kỹ thuật & AI):**
   * `Document Processing`: Pipeline xử lý tài liệu bất đồng bộ gồm `OCR Service` $\rightarrow$ `Chunking` $\rightarrow$ `Embedding`.
   * `AI Agent` & `ToolExecutorService`: Thực thi vòng lặp suy luận (Agentic ReAct Loop) và gọi công cụ thông qua giao diện đa hình `ITool` (DMS Search Tool, Knowledge Base Rule Tool, External System Query Tool, Calculator Tool).
   * `External Gateway`: Các Adapter giao tiếp chuẩn hóa với CIC, T24, DMS, LOS.
   * `Repository`: Tầng truy xuất dữ liệu bền vững.
5. **External Systems:** `CIC`, `T24`, `DMS`, `LOS`.

---

## 4. Các Luồng Xử lý & Vòng đời Trạng thái Cốt lõi

### 4.1. Vòng đời của `InteractionTurn` (Một lượt hỏi - đáp)
1. `RECEIVED`: Tiếp nhận câu hỏi (`userQuery`) từ Analyst trong một `ConversationThread`.
2. `SCOPE_CHECKING`: Kiểm tra quy tắc cơ bản và dùng LLM phân loại phạm vi câu hỏi:
   * Nếu `[OUT_OF_SCOPE]` hoặc câu hỏi quá mơ hồ thiếu dữ kiện $\rightarrow$ Chuyển sang `OUT_OF_SCOPE`, trả về hướng dẫn nhập lại và kết thúc ở `COMPLETED`.
   * Nếu `[IN_SCOPE]` $\rightarrow$ Lấy ngữ cảnh các lượt hội thoại gần nhất (VD: 5 turns gần nhất) và kích hoạt `InvestigationRun`, chuyển trạng thái sang `INVESTIGATING`.
3. `SYNTHESIZING_RESPONSE`: Khi `InvestigationRun` hoàn tất (hoặc chạm ngưỡng `MAX_STEPS`), tổng hợp câu trả lời cuối cùng kèm danh sách `Evidence` và `Citation`.
4. `COMPLETED` / `FAILED`: Lưu toàn bộ lịch sử lượt tương tác và trả về DTO cho giao diện.

### 4.2. Vòng đời của `InvestigationRun` (Vòng lặp điều tra ReAct của Agent)
1. `INITIALIZED` $\rightarrow$ `PLANNING`: Nạp ngữ cảnh hội thoại, thông tin hồ sơ và danh sách đặc tả công cụ (`toolSpecs`). LLM quyết định bước tiếp theo (Thought / Action / Stop Signal).
2. `EXECUTING_TOOL`: Nếu LLM quyết định gọi công cụ, `ToolExecutorService` thực thi công cụ tương ứng (tìm kiếm vector trong phạm vi `workspaceId`, tra cứu quy định còn hiệu lực trong Knowledge Base, gọi API CIC/T24 và lưu `ExternalQueryRecord`), trả về `Observation Data` và quay lại `PLANNING`.
3. `MAX_STEPS_EXCEEDED`: Nếu vượt quá ngân sách bước lặp/thời gian, dừng vòng lặp và chuyển sang tổng hợp trên dữ liệu hiện có.
4. `SYNTHESIZING` $\rightarrow$ `VERIFYING`:
   * Tổng hợp lập luận và trích xuất các đối tượng `Evidence` + `Citation`.
   * Parser (`parse_agent_final_output`) loại citation không tồn tại trong bộ nhớ phiên và sửa `quote_snippet` lệch nguyên văn về đúng dòng của chunk.
   * Bước kiểm chứng nhẹ (`verify_final_answer()` trong `agent/verifier.py`, phát SSE `phase="verifying"`): với mỗi câu có `[n]`, kiểm tra số trong câu có trong **chính nguồn `[n]`** (hoặc kết quả `calculate`) (đánh số `[n]` dùng chung với parser). Câu không có `[n]` bị bỏ qua. Bước này **chỉ quan sát** (ghi `state.verification` + log), không gọi LLM, không chặn/sửa câu trả lời, không có vòng quay lại `PLANNING`.
   * Chưa làm (hướng phát triển): kiểm tra mâu thuẫn giữa các bằng chứng; số liệu từ CIC/T24 chỉ đối chiếu ở mức tồn tại bản ghi.
   * Sau đó $\rightarrow$ `COMPLETED` với `terminationReason` tương ứng (`GOAL_REACHED`, `INSUFFICIENT_EVIDENCE`, `MAX_STEPS_EXCEEDED`...). Nếu lỗi nghiêm trọng/hủy bỏ $\rightarrow$ `FAILED` hoặc `CANCELED`.

### 4.3. Quy trình Nạp & Xử lý Tài liệu (Document Ingestion Pipeline)
Áp dụng chung cho cả tài liệu hồ sơ vay (`SourceDocument` đồng bộ từ DMS) và tài liệu quy định (`KnowledgeDocumentVersion` do Admin tải lên):
* `UPLOADED` $\rightarrow$ Lưu tệp gốc lên Object Storage (MinIO), tính mã băm SHA-256 (`contentHash`) để chống trùng lặp vật lý.
* `OCR_PROCESSING` $\rightarrow$ Nhận diện định dạng (PDF/ảnh scan), bóc tách văn bản thô và lưu tệp text OCR lên MinIO.
* `CHUNKING` $\rightarrow$ Làm sạch văn bản, phân tích cấu trúc và chia nhỏ thành các đoạn (`DocumentChunk`) kèm metadata (`pageNumber`, `paragraphIndex`, `boundingBoxes`).
* `EMBEDDING_INDEXED` $\rightarrow$ Sinh vector nhúng ngữ nghĩa (1024 chiều) cho từng chunk và lưu chỉ mục.
* `READY` (hoặc `FAILED_PROCESSING` nếu lỗi): Tài liệu sẵn sàng cho công cụ RAG của Agent truy vấn.

---

## 5. Ngăn xếp Công nghệ (Tech Stack) đã Thống nhất

| Thành phần | Công nghệ lựa chọn | Vai trò & Lý do kiến trúc |
| :--- | :--- | :--- |
| **Frontend** | React + TypeScript | Kiến trúc hướng Component, chặt chẽ về kiểu dữ liệu; hỗ trợ tốt các thư viện xem/highlight trực tiếp PDF, Excel, văn bản ngay trên trình duyệt. |
| **Reverse Proxy** | Nginx | Điều phối lưu lượng, chịu tải đồng thời cao, tốn ít tài nguyên. |
| **Backend API** | Python + FastAPI | Xử lý bất đồng bộ (async) hiệu năng cao, hệ sinh thái mạnh mẽ để tích hợp AI/RAG và xử lý tài liệu. |
| **LLM Inference** | vLLM (Local Deployment) | Máy chủ suy luận độc lập qua API chuẩn OpenAI, tối ưu throughput/VRAM, tách biệt hạ tầng model khỏi logic nghiệp vụ. |
| **Mô hình ngôn ngữ** | **Qwen3-14B** | Cân bằng tối ưu giữa năng lực suy luận đa bước (Agentic), hỗ trợ tiếng Việt tốt, tuân thủ trích dẫn RAG và chi phí VRAM. |
| **Lưu trữ & Vector** | PostgreSQL + `pgvector` | Lưu trữ đồng nhất dữ liệu nghiệp vụ, nhật ký kiểm toán và chỉ mục vector (1024 chiều), giảm độ phức tạp vận hành. |
| **Object Storage** | MinIO | Lưu trữ độc lập các tệp hồ sơ gốc (PDF, ảnh scan) và kết quả OCR. |
| **Hàng đợi tác vụ** | ARQ + Redis | Tách biệt các tác vụ nặng (OCR, Chunking, Embedding) chạy bất đồng bộ ở background worker, không làm nghẽn luồng HTTP. |
| **Observability** | Langfuse (Self-hosted) | Theo dõi (tracing) toàn bộ chuỗi suy luận, prompt, tool calls và độ trễ của Agent để phục vụ gỡ lỗi và đánh giá chất lượng. |