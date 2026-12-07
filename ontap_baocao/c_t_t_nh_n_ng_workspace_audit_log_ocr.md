# Đặc tả Tính năng: Workspace Thẩm định theo Khối, Lịch sử Phiên bản & OCR Hub

**Phiên bản:** 2.0 · 07/12/2026 (chốt sau buổi rà soát; thay bản 1.0)
**Phạm vi:** Các tính năng phía chuyên viên (user-facing) nhằm chuyển sản phẩm từ "khung chat" sang **bàn làm việc thẩm định**: tổ chức Workspace theo khối, lưu vết và trách nhiệm giải trình, đưa năng lực OCR ra giao diện.
*(Kiến trúc lõi của Agent và checkpoint được mô tả riêng tại `checkpoint_ki_n_tr_c_agent.md`.)*

**Nguyên tắc xuyên suốt:**
1. **Nội dung AI và nội dung của người luôn tách biệt.** Người dùng không bao giờ sửa câu chữ do AI sinh ra, nên trích dẫn của khối AI luôn khớp với nội dung khối đó.
2. **Không xóa, chỉ thêm phiên bản.** Mọi thay đổi (sinh lại, vô hiệu hóa, lưu khối soạn thảo) tạo bản ghi mới, có người thực hiện và thời điểm.
3. **Mọi nhãn và con số trên giao diện phải trả lời được câu hỏi "dựa vào đâu".**
4. **Giữ đúng ranh giới sản phẩm:** các khối là **giấy làm việc của chuyên viên** (nhận định kèm bằng chứng), *không phải* tờ trình tín dụng và không phải quyết định cấp tín dụng.

---

## 1. Cấu trúc Workspace

| Khu vực | Nội dung |
|---|---|
| **Tab Tài liệu & OCR (OCR Hub)** | Danh sách tài liệu của hồ sơ, trạng thái xử lý, chất lượng OCR, xem song song, tìm kiếm toàn văn (mục 5). |
| **Các trang Thẩm định** | Mỗi trang là một nhóm khối, ví dụ: Pháp lý, Tài chính, Phương án vay, Tài sản bảo đảm (mục 2). |
| **Hội thoại (giữ nguyên)** | Các luồng hỏi đáp hiện có, dùng để điều tra tự do ngoài các khối. |

**Các trang thẩm định do Admin quản lý bằng template**, không cứng hóa trong code. Admin cấu hình trang (nhóm) và các khối AI trong từng trang, mở rộng từ cơ chế Overview Template hiện có. *Chi tiết thiết kế template sẽ chốt sau (mục 8).*

**Trang Tài sản bảo đảm** chỉ hiển thị khi hồ sơ có TSBĐ, dựa trên trường `has_collateral` của `CreditApplication`. Trong quy trình thực tế, trường này do RM xác định khi tạo hồ sơ trên LOS, nên hệ thống không tự suy đoán.

---

## 2. Hai loại khối trong một trang

Trang thẩm định hoạt động như một trang soạn thảo kiểu Notion, gồm hai loại khối đứng xen nhau:

| | **Khối AI** | **Khối soạn thảo (của chuyên viên)** |
|---|---|---|
| Ai tạo | Admin định nghĩa trong template; Agent sinh nội dung | Chuyên viên tự thêm |
| Nội dung | Câu trả lời của Agent kèm Evidence/Citation | Văn bản rich text do người viết |
| Người dùng sửa được không | **Không.** Chỉ được sinh lại kèm chỉ dẫn, hoặc vô hiệu hóa | **Có.** Soạn thảo và bấm Lưu |
| Phiên bản | Mỗi lần sinh là một phiên bản | Mỗi lần bấm Lưu là một phiên bản |
| Hiển thị | Nhãn "AI", trích dẫn bấm được | Nhãn tác giả, không mang trích dẫn AI |

### 2.1. Khối AI
- **Sinh nội dung:** mỗi khối ứng với một câu hỏi/prompt do Admin cấu hình. Khối chạy cùng vòng điều tra (InvestigationRun) với hội thoại, nên có Evidence, Citation và guardrail như câu trả lời chat.
- **Tra cứu nguồn:** bấm vào trích dẫn để mở tài liệu gốc đúng trang, có tô sáng đoạn trích, hoặc xem bản ghi CIC/T24.
- **Hỏi theo đoạn bôi đen:** bôi đen một đoạn trong khối để hỏi ngay qua Chat Widget nhúng sẵn (đã có `SelectionAskButton`, `AskWidget`).

### 2.2. Sinh lại kèm chỉ dẫn của người (Regenerate with Human Hint)
- Khi thấy AI suy luận chưa đúng, chuyên viên nhập **một câu chỉ dẫn bổ sung** và yêu cầu sinh lại riêng khối đó. Người dùng chỉ thêm chỉ dẫn vào prompt, không sửa kết quả AI.
- Chỉ dẫn đi qua **cổng kiểm tra phạm vi** như câu hỏi thường, để chặn chỉ dẫn ngoài phạm vi hoặc chèn lệnh (prompt injection).
- **Chỉ dẫn được hiển thị ngay cạnh kết quả nó tạo ra**, kèm người nhập và thời điểm. Ai xem cũng biết khối này đã được người lái theo hướng nào. Đây là kiểm soát cần thiết vì chỉ dẫn có thể vô tình hoặc cố ý lái AI tới kết luận mong muốn (ví dụ "hãy kết luận pháp lý đầy đủ").
- Kết quả mới là **phiên bản mới**; phiên bản cũ và chỉ dẫn cũ vẫn xem được trong lịch sử.

### 2.3. Vô hiệu hóa khối AI (Disable & Report)
- Khi khối AI sai nghiêm trọng, chuyên viên vô hiệu hóa khối. Khối bị ẩn khỏi nội dung chính, hiển thị thu gọn kèm trạng thái "Đã vô hiệu hóa bởi … lúc …".
- **Bắt buộc ghi lý do**, dùng chung bộ mã lỗi chuẩn hóa của chức năng đánh giá câu trả lời (UC-09, ví dụ `WRONG_CITATION`, `HALLUCINATED_EVIDENCE`, `CALCULATION_ERROR`) kèm nhận xét. Báo cáo này đi vào cùng kho phản hồi để phục vụ cải thiện hệ thống.
- **Phạm vi:** áp dụng cho cả workspace. Mọi chuyên viên được phân công có quyền tương đương, nên ai cũng thấy trạng thái và **ai cũng có thể bật lại**. Cả hai hành động đều ghi lịch sử.

### 2.4. Khối soạn thảo của chuyên viên
- Chuyên viên **thêm khối** ở đầu, giữa hoặc cuối trang để ghi nhận định, ghi chú, kết luận của mình. Khối này không bao giờ ghi đè lên khối AI.
- Dùng trình soạn thảo rich text (TipTap). **Lưu nội dung dưới dạng JSON của TipTap (hoặc Markdown), không lưu HTML thô**, và lọc nội dung khi hiển thị để chống XSS.
- Chỉ lưu khi người dùng **bấm "Lưu"**. Đây là lựa chọn có chủ đích: hồ sơ thẩm định không cần soạn thảo đồng thời thời gian thực như Google Docs, nên tránh được toàn bộ độ phức tạp đồng bộ.
- Mỗi lần Lưu tạo **một phiên bản mới**, không ghi đè; bản cũ vẫn còn trong lịch sử.
- *Khuyến nghị nhỏ (không bắt buộc):* khi lưu, nếu người khác đã lưu phiên bản mới hơn kể từ lúc mình mở khối, hiển thị cảnh báo để người dùng xem lại trước khi lưu đè lên nội dung hiện hành. Hai bản vẫn được giữ trong lịch sử.

### 2.5. Làm mới khi có tài liệu mới
- Hệ thống **không tự sinh lại**. Khi tài liệu của hồ sơ thay đổi (thêm hoặc xử lý xong tài liệu mới), các khối AI được gắn nhãn **"Đã cũ"** (dựa trên fingerprint tài liệu, đã có trong Overview).
- Người dùng chủ động bấm **"Làm mới" theo từng trang** (Pháp lý, Tài chính…) để sinh lại các khối AI của trang đó.
- Khi làm mới: khối đang bị vô hiệu hóa **giữ nguyên** trạng thái và không sinh lại. Khối đã có chỉ dẫn được sinh lại **kèm chỉ dẫn mới nhất** của khối đó (chỉ dẫn vẫn hiển thị cạnh kết quả). Khối soạn thảo của người không bị ảnh hưởng.

---

## 3. Nhãn cảnh báo trên khối AI

Thêm trường nhãn trong CSDL và mở rộng định dạng trả về của khối. **Mỗi nhãn phải có nguồn sinh xác định:**

| Nhãn | Nguồn sinh | Loại |
|---|---|---|
| Số liệu không khớp nguồn | Bộ kiểm chứng (`verifier.py`): số trong câu có `[n]` không tìm thấy trong nguồn `[n]` | Code (tất định) |
| Không đủ căn cứ | `termination_reason = INSUFFICIENT_EVIDENCE` của phiên điều tra | Code |
| Định danh CIC không khớp MST | Cờ cảnh báo của tra cứu CIC (UC-05a) | Code |
| Đã cũ | Fingerprint tài liệu hiện tại khác fingerprint lúc sinh | Code |
| Nguồn ngoài gián đoạn | Lời gọi CIC/T24 lỗi hoặc timeout trong phiên | Code |
| *(Tùy chọn)* Bất thường / mâu thuẫn do AI phát hiện | LLM nêu trong câu trả lời | **Nhận định AI** |

**Quy tắc:** nhãn do code sinh được hiển thị như cảnh báo hệ thống. Nếu dùng nhãn do LLM tự gắn, giao diện phải ghi rõ "AI nhận định", bắt buộc kèm bằng chứng, và phải có câu kiểm thử trong bộ eval để báo được độ chính xác. Hệ thống hiện **chưa** có bước phát hiện mâu thuẫn giữa các bằng chứng bằng code, nên không được trình bày nhãn này như kiểm tra tự động.

---

## 4. Lịch sử phiên bản & Audit Log

### 4.1. Dữ liệu ghi nhận
Mỗi bản ghi gồm: **người thực hiện (User ID)**, **thời điểm**, **số phiên bản**, **loại hành động** và **nội dung**:

| Hành động | Nội dung lưu |
|---|---|
| Sinh / sinh lại khối AI | Turn/InvestigationRun tạo ra kết quả, chỉ dẫn của người (nếu có), fingerprint tài liệu |
| Vô hiệu hóa / bật lại khối AI | Mã lỗi, nhận xét |
| Thêm / lưu khối soạn thảo | Snapshot nội dung (JSON) để xem lại và so sánh |

- Dữ liệu lưu vết là **append-only**, không sửa, không xóa, cùng nguyên tắc với `ExternalQueryRecord`, `Evidence`, `Citation`.
- Lịch sử sinh của khối AI tận dụng cơ chế sẵn có: Overview đã lưu mỗi lần sinh thành một dòng mới (`workspace_overview_sections`, mỗi lần sinh là một `InteractionTurn`). Cần bổ sung: chỉ dẫn, người thực hiện, trạng thái vô hiệu hóa, nhãn.

### 4.2. Giao diện
- Hộp thoại **"Lịch sử"** trên từng khối: danh sách phiên bản (ai, lúc nào, hành động gì). Khối soạn thảo có so sánh khác biệt giữa hai phiên bản; khối AI hiển thị kết quả cũ kèm chỉ dẫn đã dùng.
- **Kịch bản demo:** hai tài khoản chuyên viên cùng làm một hồ sơ. Người A sinh lại khối kèm chỉ dẫn, người B vô hiệu hóa một khối khác và thêm khối nhận định. Mở lịch sử để thấy đủ ai làm gì, lúc nào, vì sao.

---

## 5. OCR Hub (đưa năng lực OCR ra giao diện chuyên viên)

Chuyển phần hiển thị OCR từ màn hình Admin sang một tab riêng trong Workspace.

| Tính năng | Mô tả | Hiện trạng code |
|---|---|---|
| **Bảng trạng thái tài liệu** | Danh sách tài liệu, trạng thái xử lý (đang xử lý / sẵn sàng / lỗi / cần kiểm tra), số trang | Đã có trạng thái pipeline (`UPLOADED → … → READY / FAILED_PROCESSING`) |
| **Tiền xử lý** | Cờ trang đã được tự xoay (ngang/ngược) | `ocr.py` đã phát hiện và xoay trang; **cần kiểm tra** cờ này có được lưu lại không |
| **Điểm tin cậy OCR** | Theo trang và theo tài liệu; trang dưới ngưỡng gắn "Cần kiểm tra" | `ocr.py` đã có `confidence` theo từng dòng; **cần kiểm tra** nơi lưu (DB hay file OCR trên MinIO) để tổng hợp theo trang. Trang dùng text layer có sẵn không có điểm tin cậy, hiển thị là "text gốc" |
| **Xem song song** | Một bên ảnh/PDF gốc, một bên văn bản đã trích xuất, giữ cấu trúc bảng | Đã có `PhysicalDocumentViewer`; cần thêm khung văn bản trích xuất |
| **Tìm kiếm toàn văn** | Tìm từ khóa trên toàn bộ tài liệu đã OCR của hồ sơ, bấm kết quả để nhảy đúng trang | Tái sử dụng nhánh tìm kiếm từ khóa của hybrid search |

---

## 6. Kịch bản Demo Tổng thể

1. **Mở Workspace hồ sơ:** giới thiệu Tab Tài liệu & OCR và các trang Thẩm định (trang TSBĐ chỉ xuất hiện vì hồ sơ có TSBĐ).
2. **OCR Hub:** mở một bản scan khó (trang xoay ngang hoặc bảng BCTC), bật xem song song, chỉ điểm tin cậy theo trang và trang "Cần kiểm tra", tìm một từ khóa trên toàn bộ hồ sơ.
3. **Trang Thẩm định (ví dụ Pháp lý):**
   - Chỉ các khối AI và nhãn cảnh báo; giải thích từng nhãn đến từ đâu.
   - Bấm trích dẫn để mở trang gốc có tô sáng.
   - Bôi đen một chi tiết, hỏi nhanh qua Chat Widget.
   - Tình huống AI chưa đúng: **sinh lại kèm chỉ dẫn**, chỉ cho hội đồng thấy chỉ dẫn hiển thị cạnh kết quả mới.
   - Một khối sai nghiêm trọng: **vô hiệu hóa** kèm mã lỗi.
   - **Thêm khối** nhận định của chuyên viên và bấm **Lưu**.
4. **Lịch sử & trách nhiệm giải trình:** mở lịch sử một khối mà đồng đội đã thao tác trước đó (tài khoản thứ hai).
5. **Có tài liệu mới:** khối hiện nhãn "Đã cũ", bấm **Làm mới** trang.

**Chuẩn bị demo:** các khối AI nên được sinh sẵn trước buổi bảo vệ. Theo số đo eval, mỗi lượt điều tra mất khoảng 20–100 giây, nên không chờ sinh toàn bộ trang trực tiếp trước hội đồng. Chỉ thao tác sinh lại một khối khi demo.

---

## 7. Ảnh hưởng tới phân tích thiết kế, eval và vận hành

- **Use case cần bổ sung/cập nhật:** xem trang thẩm định; sinh lại khối kèm chỉ dẫn; vô hiệu hóa/bật lại khối; thêm và lưu khối soạn thảo; xem lịch sử khối; làm mới trang; xem OCR Hub; Admin quản lý template trang/khối (mở rộng UC hiện có). Mỗi use case cần đặc tả và căn cứ chọn biểu đồ.
- **Biểu đồ cần cập nhật:** biểu đồ lớp (khối, phiên bản khối, nhãn, nhóm trang), biểu đồ trạng thái của khối AI (đang sinh → hoàn tất / lỗi → đã cũ → vô hiệu hóa), biểu đồ tuần tự cho "sinh lại kèm chỉ dẫn".
- **Eval:** golden set hiện chấm hỏi đáp. Cần thêm câu kiểm thử cho các khối mặc định của từng trang, hoặc nêu rõ khối dùng chung vòng điều tra đã được đánh giá. Nếu dùng nhãn do LLM gắn (mục 3), phải đo độ chính xác của nhãn.
- **Chi phí:** chi phí LLM mỗi hồ sơ ≈ số khối × chi phí một lượt điều tra, cộng các lần làm mới. Ghi số liệu này vào phần chi phí vận hành của báo cáo.
- **Phạm vi task (theo `AGENTS.md`):** tính năng đụng user-app (trang thẩm định, OCR Hub), admin-app (template), backend module overview/workspace/knowledge. Phải xác định phần nào thuộc task của ai trước khi code.

---

## 8. Việc còn mở

| # | Nội dung | Trạng thái |
|---|---|---|
| 1 | Thiết kế chi tiết template trang/khối cho Admin (cấu trúc nhóm, thứ tự, điều kiện hiển thị theo `has_collateral`) | Chốt sau |
| 2 | Có dùng nhãn "bất thường/mâu thuẫn" do LLM gắn hay chỉ dùng nhãn do code sinh | Chưa chốt (khuyến nghị: bản đầu chỉ dùng nhãn do code) |
| 3 | Cờ xoay trang và điểm tin cậy OCR đang được lưu ở đâu | Cần kiểm tra code trước khi ước lượng |
| 4 | Cảnh báo khi lưu khối soạn thảo mà đã có phiên bản mới hơn (mục 2.4) | Tùy chọn |
| 5 | Phân chia task giữa các thành viên | Chưa chốt |
