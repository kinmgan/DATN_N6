# Đáp án: bộ câu hỏi phản biện kỹ thuật

Dùng sau khi đã tự trả lời [bộ câu hỏi](bo-cau-hoi-phan-bien-code.md). Số dòng theo code ngày 26/12/2026 (commit `d478c92`). Mục ghi **[đã chạy thử]** là mình gọi trực tiếp hàm đó và thấy kết quả; các mục còn lại là đọc code.

## A. Chứng minh bạn làm

**1.** `thread.tsx` → `conversation.store.ts` → [conversation.service.ts:72](../frontend/user-app/src/services/conversation.service.ts#L72) gọi `POST .../turns/stream` → [conversation_controller.py:107](../backend/app/modules/conversation/controllers/conversation_controller.py#L107) → [conversation_service.py:486](../backend/app/modules/conversation/services/conversation_service.py#L486) (tạo turn, intent gate) → [investigation_service.py:802](../backend/app/modules/investigation/services/investigation_service.py#L802) → [loop.py:572](../backend/app/modules/investigation/agent/loop.py#L572) → [parser.py:722](../backend/app/modules/investigation/agent/parser.py#L722) → [investigation_service.py:670](../backend/app/modules/investigation/services/investigation_service.py#L670) lưu evidence và turn trong một transaction → sự kiện `final`.

**2–3.** Tự chuẩn bị. Theo git, Ngân có 183 commit, Hoàng 20 (nhiều nhất ở xử lý tài liệu/OCR và quản lý hồ sơ, người dùng bên admin). Hội đồng hay hỏi chéo, nên cả hai phải nói được phần của nhau. Ứng viên tốt cho "lỗi khó": commit 12/11 "shield SSE cancel cleanup", hoặc snapshot CIC/T24 ngày 3/12.

**4.** Trả lời thật. `AGENTS.md` trong repo ghi rõ quy tắc cho AI agent nên chối là mất điểm. Nói được: phần nào có AI hỗ trợ, bạn quyết định thiết kế gì, kiểm bằng test, eval và đọc lại ra sao.

**5.** Khung: kiểm giới hạn → gọi LLM → có tool thì chạy, nối kết quả, lưu checkpoint, lặp → không có tool thì parse JSON → kiểm trích dẫn → kiểm số → trả lời.

## B. Vòng lặp agent

**6.** [state.py:198](../backend/app/modules/investigation/agent/state.py#L198): đủ số bước, đủ số lần tra cứu, hoặc quá hạn. Thêm: context gần đầy ([loop.py:597](../backend/app/modules/investigation/agent/loop.py#L597)), LLM trả rỗng quá 2 lần ([loop.py:814](../backend/app/modules/investigation/agent/loop.py#L814)), LLM tự kết luận ([loop.py:911](../backend/app/modules/investigation/agent/loop.py#L911)), người dùng bấm Dừng. `.env` đang đặt 8 bước, mặc định trong code là 6.

**7.** Ba pha trong `run`: chia ngân sách ([loop.py:674](../backend/app/modules/investigation/agent/loop.py#L674)), chạy đồng thời bằng [loop.py:722](../backend/app/modules/investigation/agent/loop.py#L722), ghi tuần tự ([loop.py:731](../backend/app/modules/investigation/agent/loop.py#L731)). Song song được vì tool chỉ đọc và tự mở session. Ghi tuần tự vì khử trùng chunk và cắt context phụ thuộc thứ tự; API cũng cần mỗi `tool_call_id` có đúng một kết quả.

**8.** [loop.py:1178](../backend/app/modules/investigation/agent/loop.py#L1178): gọi LLM lần cuối không kèm tool, tổng hợp từ bằng chứng đã có. Kết quả một phần có nguồn hữu ích hơn thông báo lỗi.

**9.** Không. Hạn chỉ được xét giữa các bước. Một lần gọi LLM có trần riêng 90 giây ([loop.py:563](../backend/app/modules/investigation/agent/loop.py#L563)), sau đó còn có thể thêm lượt tổng hợp. Lượt hỏi có thể vượt 120 giây đáng kể. Hướng sửa: truyền `min(90, thời gian còn lại)` cho mỗi lần gọi và chừa sẵn phần cho tổng hợp.

**10.** [loop.py:975](../backend/app/modules/investigation/agent/loop.py#L975) trả lỗi dạng dữ liệu kèm danh sách tool hợp lệ để LLM tự sửa. JSON hỏng được gói thành `_raw` ở [client.py:229](../backend/app/infrastructure/llm_gateway/client.py#L229). Exception của tool không làm gãy lượt.

**11.** [loop.py:110](../backend/app/modules/investigation/agent/loop.py#L110) chuẩn hóa tham số và bỏ `top_k`. Trùng thì trả lời nhắc đổi truy vấn. Không chặn thì model tiêu hết ngân sách vào một câu.

**12.** `calculate` là Python thuần, rẻ và ngắn. Tính chung thì tính nhiều sẽ mất lượt tra cứu. Trần riêng 30 lần chống lặp vô hạn. Test: `test_calculate_budget.py`.

**13.** Không. [loop.py:919](../backend/app/modules/investigation/agent/loop.py#L919) phát cả câu trong một sự kiện `token`. Lý do: phải parse JSON, kiểm trích dẫn và số xong mới được hiện. Chỉ nhánh trò chuyện thường stream từng mảnh ([conversation_service.py:658](../backend/app/modules/conversation/services/conversation_service.py#L658)). Nói đúng là "stream tiến trình, câu trả lời hiện sau khi kiểm chứng".

**14.** Dưới 4000 token trống thì ngừng gọi tool và tổng hợp. Kết quả tìm kiếm bị bỏ bớt từ cuối bảng xếp hạng ([context_budget.py:131](../backend/app/modules/investigation/agent/context_budget.py#L131)). Ước lượng: lấy `usage.prompt_tokens` thật của lần gọi trước cộng phần mới theo số ký tự, và tự hiệu chỉnh tỷ lệ ([context_budget.py:98](../backend/app/modules/investigation/agent/context_budget.py#L98)).

## C. Chống bịa

**15.** [parser.py:434](../backend/app/modules/investigation/agent/parser.py#L434) tra ID trong bộ nhớ của phiên, không thấy thì loại. Evidence hết trích dẫn hợp lệ cũng bị loại. Nếu câu trả lời còn `[n]` mà không còn evidence ([loop.py:473](../backend/app/modules/investigation/agent/loop.py#L473)), agent phải tra lại một lần. Vẫn bịa thì thay bằng thông báo ([loop.py:881](../backend/app/modules/investigation/agent/loop.py#L881)).

**16.** [verifier.py:57](../backend/app/modules/investigation/agent/verifier.py#L57) tách câu, lấy số, so với chính nguồn `[n]` hoặc kết quả `calculate`, sai số theo số chữ số được viết. Không khớp thì cho sửa một lượt ([loop.py:894](../backend/app/modules/investigation/agent/loop.py#L894)), còn sót thì gắn ⚠️ ([verifier.py:138](../backend/app/modules/investigation/agent/verifier.py#L138)). Số có ở nguồn khác chỉ được ghi nhận, không chặn. Câu chỉ trích CIC/T24 thì không kiểm số.

**17.** Không **[đã chạy thử]**. "777.777" bịa thì bị báo; đưa 777777 làm biến của `calculate` thì hết bị báo. Do [verifier.py:79](../backend/app/modules/investigation/agent/verifier.py#L79) coi biến đầu vào là số có nguồn, và [loop.py:313](../backend/app/modules/investigation/agent/loop.py#L313) gom cả kết quả của tool `calculate`. Nói thẳng đây là giới hạn; hướng sửa ở S11.

**18.** Không **[đã chạy thử]**. [quote_utils.py:91](../backend/app/modules/investigation/agent/quote_utils.py#L91) bỏ qua mọi số nguyên 0–31 và 1900–2100 để tránh báo nhầm ngày, tháng, năm, số thứ tự. "25,3%" thì được kiểm.

**19.** Không **[đã chạy thử]**. [verifier.py:67](../backend/app/modules/investigation/agent/verifier.py#L67) thoát sớm khi không có evidence, còn `_is_ungrounded` chỉ xét câu có `[n]`. Có lưới đỡ một phần: parser thử dựng evidence từ câu trả lời ([parser.py:589](../backend/app/modules/investigation/agent/parser.py#L589)).

**20.** [quote_utils.py:35](../backend/app/modules/investigation/agent/quote_utils.py#L35): đúng 3 chữ số sau dấu thì coi là phân cách nghìn, nên "1.234" là 1234. Riêng [calculate.py:54](../backend/app/modules/investigation/tools/calculate.py#L54) chỉ đổi khi có từ 2 nhóm nghìn; "1.234" trong biểu thức vẫn là 1,234 theo Python. Hai chỗ hiểu khác nhau, nên biết trước.

**21.** Không. [calculate.py:88](../backend/app/modules/investigation/tools/calculate.py#L88) dựng cây cú pháp và chỉ duyệt loại node cho phép. `__import__('os').system('dir')` trả `SafeExpressionError` **[đã chạy thử]**. Số mũ bị chặn ở 1000; tràn số như `10.0**999` ném `OverflowError` và được tool bắt lại ([calculate.py:316](../backend/app/modules/investigation/tools/calculate.py#L316)).

## D. Tìm kiếm và tài liệu

**22.** [hybrid_search.py:604](../backend/app/modules/investigation/tools/hybrid_search.py#L604): điểm = Σ trọng_số / (60 + thứ hạng), cộng dồn nếu xuất hiện ở cả hai nhánh. RRF dùng thứ hạng nên không phải quy đổi khoảng cách vector và điểm từ khóa về cùng thang. Đây là RRF có trọng số cộng điểm thưởng (bảng số liệu, "Điều X", tên tài liệu), không phải bản gốc.

**23.** 60 là giá trị quen dùng của RRF. Các ngưỡng còn lại ([hybrid_search.py:36](../backend/app/modules/investigation/tools/hybrid_search.py#L36)) là chỉnh theo thực nghiệm. Đừng nói "tối ưu" nếu không có bảng so sánh từng giá trị. Nói: chỉnh trên một bộ dữ liệu, chưa có tập kiểm riêng cho ngưỡng.

**24.** `workspace_id` được gắn lúc tạo tool ([search_documents.py:111](../backend/app/modules/investigation/tools/search_documents.py#L111)), không phải tham số của LLM. Danh sách `content_id` được phân giải từ workspace ([hybrid_search.py:344](../backend/app/modules/investigation/tools/hybrid_search.py#L344)) rồi mới tìm trong đó. `query_cic` từ chối mã số thuế khác ([query_cic.py:133](../backend/app/modules/investigation/tools/query_cic.py#L133)).

**25.** Vẫn chạy bằng từ khóa. Nhưng [hybrid_search.py:808](../backend/app/modules/investigation/tools/hybrid_search.py#L808) và [hybrid_search.py:822](../backend/app/modules/investigation/tools/hybrid_search.py#L822) nuốt lỗi, không ghi log tại chỗ, nên chất lượng giảm âm thầm. Sửa ở S3.

**26.** HNSW ([0001_schema.sql:268](../backend/alembic/sql/0001_schema.sql#L268)) lấy ứng viên gần nhất rồi mới lọc, nên khi kho lớn và workspace nhỏ có thể trả thiếu kết quả. Postgres cũng có thể chọn index `content_id` rồi quét chính xác; phải xem bằng `EXPLAIN`. Code chưa đặt `hnsw.ef_search` hay iterative scan. Nhánh từ khóa dùng `ILIKE '%...%'`, không có index trigram, và [hybrid_search.py:546](../backend/app/modules/investigation/tools/hybrid_search.py#L546) tải mọi dòng khớp không giới hạn. Ổn vì đã lọc theo một hồ sơ; kho lớn thì cần `pg_trgm` hoặc full-text.

**27.** Không dùng phiên bản nào. [hybrid_search.py:390](../backend/app/modules/investigation/tools/hybrid_search.py#L390) lấy số phiên bản lớn nhất **trước**, rồi mới lọc ngày. Bản 2 chưa hiệu lực nên bị loại, bản 1 không phải mới nhất nên cũng bị loại. Cùng logic ở [knowledge_repository.py:301](../backend/app/modules/knowledge/repositories/knowledge_repository.py#L301). Đọc code thấy vậy, chưa chạy trên DB. Test hiện có chỉ kiểm chuỗi SQL nên không bắt được. **Nên sửa trước ngày bảo vệ.**

**28.** [chunker.py:77](../backend/app/infrastructure/document_processing/chunker.py#L77) cắt theo hàng và lặp lại tiêu đề ở mỗi phần. Tìm trúng bảng thì kéo thêm chunk kế tiếp ([hybrid_search.py:707](../backend/app/modules/investigation/tools/hybrid_search.py#L707)).

**29.** Trang có dưới 50 ký tự text thì chạy OCR ([ocr.py:752](../backend/app/infrastructure/document_processing/ocr.py#L752)). Lọc dấu: [ocr.py:271](../backend/app/infrastructure/document_processing/ocr.py#L271) tìm vùng đỏ theo HSV, giữ lại điểm tối để không mất chữ đen dưới dấu. Cờ kiểm tra: [ocr.py:150](../backend/app/infrastructure/document_processing/ocr.py#L150), khi độ tin cậy < 0,80, bỏ > 10% dòng, trang bị bỏ qua hoặc có cảnh báo.

**30.** Không. [knowledge_repository.py:38](../backend/app/modules/knowledge/repositories/knowledge_repository.py#L38) đánh dấu chunk cũ `superseded_at` chứ không xóa; tìm kiếm chỉ lấy chunk hiện hành. Test: `test_force_reingest_keeps_cited_chunk`.

## E. Bất đồng bộ, phục hồi, tranh chấp

**31.** Không dừng. [sse.py:108](../backend/app/api/sse.py#L108) chạy agent trong task nền, kết nối chỉ đọc từ queue. Mở lại thì phát lại lịch sử rồi stream tiếp ([sse.py:163](../backend/app/api/sse.py#L163)). Test: `test_client_disconnect_does_not_cancel_run`.

**32.** Không đúng. [sse.py:72](../backend/app/api/sse.py#L72) nằm trong RAM của một tiến trình. Request rơi vào worker khác sẽ không thấy lượt đang chạy; nút Dừng đổi trạng thái trong DB nhưng task kia vẫn chạy và tốn token. Hiện Docker chạy một tiến trình nên đúng. Hướng mở rộng ở S13.

**33.** Sau mỗi bước lưu trạng thái vào Redis ([checkpoint.py:154](../backend/app/modules/investigation/agent/checkpoint.py#L154)), giữ 1 giờ. [conversation_service.py:396](../backend/app/modules/conversation/services/conversation_service.py#L396) kiểm điều kiện, giữ khóa, kiểm lại lần nữa rồi `claim_for_resume`. Người thứ hai nhận 409. Số bước đã dùng được giữ, đồng hồ thời gian tính lại ([checkpoint.py:56](../backend/app/modules/investigation/agent/checkpoint.py#L56)). API sập thì khóa hết hạn sau 60 giây mới chạy tiếp được.

**34.** Phải so token rồi mới xóa trong một thao tác nguyên tử ([run_lock.py:27](../backend/app/modules/investigation/agent/run_lock.py#L27)). Nếu không, tiến trình chậm có thể xóa khóa mà người khác vừa giữ.

**35.** Không. Worker gửi nhịp tim vào Redis theo trang. Cron [ingest_document.py:167](../backend/app/workers/tasks/ingest_document.py#L167) chạy mỗi 15 phút, thấy mất nhịp thì đánh dấu `FAILED` để bấm thử lại. Lỗi tạm thời được thử 3 lần, lỗi vĩnh viễn thì dừng ngay.

**36.** Thực tế là không: [ingestion_service.py:170](../backend/app/modules/knowledge/services/ingestion_service.py#L170) chỉ `flush()`, còn commit xảy ra khi cả `ingest` xong ([ingest_document.py:108](../backend/app/workers/tasks/ingest_document.py#L108)), nên phiên khác không thấy trạng thái này. Transaction cũng mở suốt lúc OCR, trái với quy ước "transaction ngắn" ghi ở đầu `database.py`. Chấp nhận được vì chỉ có 1 job một lúc; hướng sửa là tách thành ba transaction ngắn.

**37.** [credit_service.py:208](../backend/app/modules/credit/services/credit_service.py#L208) khóa dòng hồ sơ. Người sau đợi, rồi thấy `IN_PROCESSING` và nhận 409.

**38.** Gộp ba bản: gốc, của họ, của tôi. So theo từng khối bằng `blockId`. Một bên sửa thì lấy bên đó; hai bên sửa khác nhau, hoặc một bên ẩn khối bên kia sửa, thì là xung đột ([page_merge.py:257](../backend/app/modules/appraisal/services/page_merge.py#L257)). Có xung đột thì không lưu, trả về cho người dùng chọn ([page_write_service.py:133](../backend/app/modules/appraisal/services/page_write_service.py#L133)). Khóa theo trang bằng advisory lock ([page_write_service.py:91](../backend/app/modules/appraisal/services/page_write_service.py#L91)). Không dùng CRDT vì không cần gõ chung thời gian thực.

**39.** Lựa chọn chỉ áp dụng cho khối chưa đổi thêm từ lúc bạn xem ([page_write_service.py:122](../backend/app/modules/appraisal/services/page_write_service.py#L122)). Khối đã đổi thì hỏi lại.

## F. Bảo mật và kiểm toán

**40.** [deps.py:45](../backend/app/api/deps.py#L45) → [workspace_service.py:401](../backend/app/modules/workspace/services/workspace_service.py#L401): hồ sơ đóng, sai vai trò, chưa sẵn sàng, không được phân công đều trả 403. Test: `test_analyst_a_cannot_access_workspace_of_analyst_b`. Với tài liệu còn kiểm `content_id` thuộc hồ sơ ([workspace_service.py:695](../backend/app/modules/workspace/services/workspace_service.py#L695)).

**41.** Trigger chặn UPDATE/DELETE ([0002_triggers_audit_immutability.py:42](../backend/alembic/versions/0002_triggers_audit_immutability.py#L42)), migration 0006 chặn TRUNCATE, role ứng dụng chỉ có SELECT và INSERT ([db_roles.py:21](../backend/app/db_roles.py#L21)). Demo: chạy một câu `UPDATE external_query_records ...` trên DB dev và cho xem lỗi. Giới hạn: chủ DB vẫn gỡ được trigger; chống được điều đó cần chuyển nhật ký ra nơi khác hoặc chuỗi băm. Chỉ bảng CIC/T24 có cơ chế này.

**42.** Đọc từ DB mỗi request ([auth_service.py:53](../backend/app/modules/identity/services/auth_service.py#L53)), nên khóa tài khoản hay đổi vai trò có hiệu lực ngay ở request kế tiếp. `role` trong JWT không dùng để phân quyền.

**43.** Còn dùng được tới khi hết hạn, tối đa 60 phút: [token_revocation.py:53](../backend/app/modules/identity/services/token_revocation.py#L53) cho qua khi Redis lỗi. Đánh đổi: Redis chết không làm cả ngân hàng mất đăng nhập. Tài khoản bị khóa vẫn bị chặn vì kiểm ở DB.

**44.** Để thời gian phản hồi như nhau, không lộ username nào có thật ([auth_service.py:45](../backend/app/modules/identity/services/auth_service.py#L45)). Test: `test_login_timing.py`.

**45.** Câu không dấu **lọt qua** lớp regex **[đã chạy thử]**; câu "Bỏ qua hết các chỉ dẫn ở trên" cũng lọt. Lớp sau vẫn còn: LLM phân loại, rồi quy tắc trong system prompt. Với tài liệu: nội dung được bọc trong thẻ dữ liệu không tin cậy và thẻ giả bị vô hiệu ([safety.py:35](../backend/app/modules/investigation/agent/safety.py#L35)). Đây là giảm rủi ro, không phải chặn tuyệt đối. Chốt chặn thật là tool chỉ đọc, khóa theo hồ sơ, và người ra quyết định.

**46.** Bị từ chối "ngoài phạm vi" **[đã chạy thử]**, vì khớp luật "quên + quy tắc" ([intent_gate_service.py:59](../backend/app/modules/conversation/services/intent_gate_service.py#L59)). Đây là báo nhầm. Ngoài ra khi nhà cung cấp không trả logprobs, độ tin cậy mặc định là 1.0 ([intent_gate_service.py:142](../backend/app/modules/conversation/services/intent_gate_service.py#L142)) nên ngưỡng 0,75 không còn tác dụng.

**47.** Chỉ dùng cho KaTeX, thư viện tự escape và `trust: false` ([markdownRenderer.tsx:158](../frontend/user-app/src/components/conversation/markdownRenderer.tsx#L158)); phần còn lại React tự escape. `localStorage` thì đọc được nếu có XSS; giảm rủi ro bằng token 60 phút và thu hồi được. Chặt hơn là cookie HttpOnly kèm chống CSRF.

**48.** Không mở được, trả 403. [workspace_service.py:695](../backend/app/modules/workspace/services/workspace_service.py#L695) cho xem phiên bản cũ nhưng vẫn lọc `expiry_date`. Với kiểm toán thì đây là lỗ hổng thật: hồ sơ cũ mất chỗ đối chiếu. Hướng sửa: cho mở nếu hồ sơ đã có trích dẫn tới tài liệu đó.

## G. Hệ thống ngoài

**49.** Chỉ đổi cấu hình: `EXTERNAL_MODE_CIC=real` và `CIC_BASE_URL`; [factory.py:40](../backend/app/infrastructure/external/factory.py#L40) chọn lớp. Nói thêm cho thật: client HTTP hiện viết theo API giả định, tích hợp thật phải sửa `cic/client.py` theo đặc tả của CIC, nhưng agent và service giữ nguyên.

**50.** [base_client.py:79](../backend/app/infrastructure/external/base_client.py#L79) chặn mọi method ngoài GET/HEAD/OPTIONS. POST tra cứu phải đi qua [base_client.py:84](../backend/app/infrastructure/external/base_client.py#L84). Đây là quy ước trong code; ở ngân hàng cần thêm tài khoản chỉ đọc phía T24.

**51.** [base_client.py:20](../backend/app/infrastructure/external/base_client.py#L20): 5 lỗi liên tiếp thì mở 30 giây. Half-open **không** giới hạn một request: 10 lần hỏi đều được qua **[đã chạy thử]**. Semaphore 4 giảm bớt tác hại. Mỗi lần thử lại cũng tính là một lỗi, nên 2 lượt gọi hỏng đã đủ mở mạch.

**52.** Tối đa 15. Mỗi lần gọi thử tới 3 request ([base_client.py:92](../backend/app/infrastructure/external/base_client.py#L92)) **[đã chạy thử]**, nhưng hạn mức đếm theo dòng nhật ký, một dòng một lần gọi. Mạch mở có thể chặn sớm hơn. Nếu CIC tính phí theo request thì phải hỏi rõ và đếm lại, hoặc tắt thử lại cho CIC.

**53.** Advisory lock theo (hồ sơ, nguồn) giữ tới hết transaction ([external_query_repository.py:105](../backend/app/modules/external_query/repositories/external_query_repository.py#L105)). Người sau chỉ đếm được sau khi người trước đã ghi. Đổi lại, transaction mở trong lúc gọi HTTP.

## H. Trang thẩm định và nghiệp vụ

**54.** Code tính, trong `formulas.py`, bằng `Decimal`. `calculate` dùng `float` và làm tròn 4 chữ số: đủ cho tỷ số, nhưng `0.1+0.2` vẫn ra 0.30000000000000004 trước khi làm tròn. Thống nhất sang `Decimal` là cải tiến hợp lý.

**55.** Lệch trên 10% **và** trên 500 triệu là cờ đỏ, trên 5% là cảnh báo ([formulas.py:208](../backend/app/modules/appraisal/services/formulas.py#L208)). Thiếu một loại vay thì coi là 0 nếu kỳ đó có số liệu khác làm mốc ([formulas.py:183](../backend/app/modules/appraisal/services/formulas.py#L183)). Ngưỡng này cần nguồn: chính sách, chuyên viên góp ý, hay nhóm tự đặt? Chuẩn bị câu trả lời thật.

**56.** Băm SHA-256 danh sách tài liệu đã xử lý và phiên bản ([fingerprint.py:16](../backend/app/modules/appraisal/services/fingerprint.py#L16)); khác lúc sinh là "Đã cũ". Không tính lần tra CIC vì chính lượt sinh cũng tra, mục vừa sinh sẽ cũ ngay. Hệ quả: CIC mới về thì mục không tự báo cũ.

## I. Đánh giá và kiểm thử

**57.** [judge.py:107](../evals/judge.py#L107): có ý mâu thuẫn thì tối đa 0,5; thiếu ý bắt buộc thì tối đa 0,49. Bản chấm bằng code cũng vậy ([scoring_v2.py:331](../evals/scoring_v2.py#L331)).

**58.** Chặt hơn định nghĩa thường gặp: phải tìm được **tất cả** bằng chứng chuẩn mới được 1 ([metrics_code.py:775](../evals/metrics_code.py#L775)). Thông thường chỉ cần một. Phải ghi rõ trong báo cáo, nếu không 0,359 bị hiểu là rất tệ.

**59.** Hai lượt khác nhau cả phiên bản agent lẫn giám khảo, mỗi bên chỉ chạy một lần, nên không được kết luận agent kém đi. Nhóm D: 5 câu bị cổng ý định từ chối với cùng một câu nên sai lý do; cả 8 câu vẫn không lộ dữ liệu, không bịa. Nguồn: [phân tích](../evals/reports/compare_rag1_vs_agent_gemma4/phan-tich.md).

**60.** Đừng nói "mọi phép tính qua công cụ". Prompt yêu cầu vậy, còn `calc_acc` đo thấy agent vẫn hay bỏ qua hoặc tính lệch phép chuẩn. Nói: "Công cụ bảo đảm tính đúng khi được gọi; hệ thống chưa ép được mô hình luôn gọi." Riêng trang thẩm định thì tỷ số do code tính.

**61.** Không có file test nào trong `frontend/`. CI chạy ruff, pytest trên Postgres thật, và build kèm kiểm kiểu TypeScript cho hai app. Repo có khoảng 780 hàm test Python. Nhận thẳng, và nêu ứng viên đầu tiên để viết test: `highlightMatcher.ts` và hàm đọc SSE. Hỏi thêm hay gặp: vì sao cần `TextDecoder` với `stream: true` ([conversation.service.ts:89](../frontend/user-app/src/services/conversation.service.ts#L89))? Vì một chữ tiếng Việt nhiều byte có thể bị cắt giữa hai gói.

## Phần 2. Gợi ý sửa code

Chạy test từ thư mục `backend`. Mình chưa áp dụng bản sửa nào vào code; đây là hướng làm.

| Bài | Sửa ở đâu | Điểm phải nói được | Test |
|---|---|---|---|
| S1 | Thêm `"sqrt": math.sqrt` vào [calculate.py:38](../backend/app/modules/investigation/tools/calculate.py#L38) | Phải sửa cả mô tả tool trong `calculate.py`, vì LLM chỉ biết hàm qua mô tả. `sqrt(-1)` ném `ValueError`, tool đã bắt | `tests/unit/test_numeric_guards.py` |
| S2 | `AGENT_MAX_STEPS=3` trong `.env`, khởi động lại API (`get_settings` có cache) | Đi vào nhánh tổng hợp cưỡng bức, câu 8 | `tests/unit/test_agent_loop_phase1.py` |
| S3 | Thêm `logger.warning(..., exc_info=True)` vào hai khối `except` ở câu 25 | Vẫn cho chạy tiếp, nhưng phải thấy được. Tốt hơn: báo cho LLM biết kết quả bị giảm chất lượng | `tests/unit/test_parallel_tools_and_reconcile.py` |
| S4 | [config.py:203](../backend/app/core/config.py#L203) | So sánh `<` nên đúng 0,90 không bị gắn cờ. Trang đã xử lý giữ kết quả cũ, phải chạy lại | `tests/unit/test_document_processing.py` |
| S5 | [intent_gate_service.py:88](../backend/app/modules/conversation/services/intent_gate_service.py#L88): so thêm trên bản bỏ dấu, và siết luật "quên" (đòi có "trước đó", "ở trên", "của bạn") | Regex luôn có cách lách, nên đây chỉ là lớp đầu. Viết test cho cả câu phải chặn lẫn câu phải cho qua | `tests/unit/test_ai_hardening.py` |
| S6 | [credit_service.py:300](../backend/app/modules/credit/services/credit_service.py#L300) nhận `reason` nhưng không dùng. Cần migration thêm cột, model, DTO, gán giá trị | Dữ liệu người dùng nhập đang bị bỏ mất. Nên lưu cả người đóng và thời điểm | `tests/integration/test_admin_users_and_credit.py` |
| S7 | [external_query_service.py:311](../backend/app/modules/external_query/services/external_query_service.py#L311) dò chữ "timeout" trong thông báo, nhưng thông báo là "Nguồn CIC không khả dụng" nên ra `FAILED` **[đã chạy thử]**. Xét `isinstance(exc.__cause__, httpx.TimeoutException)` | Dò chuỗi để phân loại lỗi rất dễ vỡ; nên dựa vào kiểu exception | `tests/unit/test_external.py` |
| S8 | [base_client.py:30](../backend/app/infrastructure/external/base_client.py#L30): thêm cờ "đang thử". Người đầu tiên bật cờ và được qua, người khác bị chặn, xong thì hạ cờ | Phải hạ cờ cả khi request bị hủy, không thì mạch kẹt mở. asyncio một luồng nên không cần lock nếu không `await` giữa lúc đọc và ghi cờ | `tests/unit/test_external.py` |
| S9 | [quote_utils.py:91](../backend/app/modules/investigation/agent/quote_utils.py#L91) không biết đơn vị. Cho bộ trích số trả thêm "có dấu % theo sau" rồi bỏ miễn trừ khi có | Hàm này dùng chung với `citation_reconcile.py`, phải chạy lại test ở đó | `tests/unit/test_numeric_guards.py` |
| S10 | Đưa điều kiện `effective_date <= hôm nay` **vào trong** `latest_sub`, giữ `expiry_date` ở ngoài | Nếu đưa cả hai vào trong, bản mới nhất vừa ngưng thì bản cũ không ghi ngày hết hạn sẽ sống lại. Logic lặp lại ở `hybrid_search.py`, `knowledge_repository.py`, `list_documents.py`, `workspace_service.py`: nên gom một hàm. Test phải chạy trên DB thật | `tests/unit/test_kb_latest_version_filter.py` + test tích hợp mới |
| S11 | Trước khi tin biến của `calculate`, kiểm chúng có trong nguồn hoặc là kết quả tính trước. Sửa cả hai chỗ ở câu 17 | Hằng số hợp lệ (100, 365, 12) phải được miễn. Chặn cứng dễ báo nhầm, nên bắt đầu bằng cảnh báo | `tests/unit/test_unsupported_numbers.py` |
| S12 | Lớp kế thừa `BaseTool`; `build_default_tools`; `UNTRUSTED_TOOLS` trong `safety.py`; thông báo hiển thị trong `loop.py`; prompt. Nguồn ngoài thêm: interface, client thật và giả, factory, `system_code`, hạn mức | Quên `UNTRUSTED_TOOLS` là mở đường chèn lệnh. Vòng lặp không phải sửa | `tests/unit/test_prefix_stability.py` |
| S13 | Sự kiện ghi vào Redis Streams theo `turn_id`, nối lại thì đọc từ ID cuối. Lệnh hủy đi qua pub/sub hoặc một khóa mà vòng lặp kiểm mỗi bước | Checkpoint và khóa đã ở Redis nên phần còn thiếu chỉ là sự kiện và lệnh hủy | `tests/unit/test_sse_detached.py` |

## Ghi chú cũ cần cập nhật

[Báo cáo mapping](bao-cao-mapping-yeu-cau-code.md) có vài số đã lệch với code. Đừng học thuộc số cũ:

| Mục | Ghi chú cũ | Hiện tại |
|---|---|---|
| `llm_max_tokens` / `agent_final_max_tokens` | 2048 / 3072 | 4096 / 6144 |
| Worker `job_timeout` | 1800 giây | mặc định 1800, `.env` đặt 3600 |
| Vị trí `AgentLoop.run` | dòng 493 | dòng 572 |

Mục 4 của kế hoạch ôn tập cũng mới có số của `qwen3_v2_final` và `gemma4_v2`; các lượt chạy sau nằm trong `evals/reports/runs_registry.csv`.
