# KẾ HOẠCH ÔN TẬP, HOÀN THIỆN VÀ BẢO VỆ ĐỒ ÁN — KIM CHỈ NAM

> **Đề tài:** Hệ thống hỗ trợ xác minh thông tin trong thẩm định hồ sơ vay doanh nghiệp sử dụng LLM (DATN_N6)
> **Lập ngày:** 05/12/2026 (thứ 7) · **Nguồn:** `ontap_baocao/thong-tin-tong-quan.md` + rà soát mã nguồn thực tế + các bổ sung trong buổi trao đổi.
> **Nguyên tắc:** *Không chịu đấm.* Mỗi lỗ hổng phải được **sửa** (nếu kịp) hoặc **chủ động nêu ra kèm hướng khắc phục** (nếu không kịp). Không có câu hỏi nào của hội đồng được phép là câu hỏi lần đầu nhóm nghe thấy.

---

## Mục lục

0. Cách dùng tài liệu này
1. Hội đồng và chiến lược phòng thủ
2. Các quyết định đã chốt
3. Điểm mạnh đã có bằng chứng (vũ khí phản biện)
4. Số liệu hiện có và những chỗ yếu trong số liệu
5. Danh mục công việc theo 8 luồng (workstream)
6. Runbook phiên GPU cloud
7. Lịch thực hiện theo ngày
8. Ngân hàng câu hỏi phản biện dự đoán
9. Bộ tài liệu đầu ra phải có
10. Rủi ro của chính kế hoạch và phương án dự phòng
11. Phụ lục: vị trí file tham chiếu

---

## 0. Cách dùng tài liệu này

- Mỗi đầu việc có **mã** (`UI-01`, `SEC-03`, …) để dùng khi giao việc, viết commit và báo cáo tiến độ.
- Cột **Loại**:
  - `SỬA`: phải thay đổi code hoặc cấu hình.
  - `ÔN`: chỉ cần chuẩn bị lập luận hoặc tài liệu.
  - `CẢ HAI`: làm cả hai.
- Cột **Ưu tiên**:
  - `P0`: không làm thì gần như chắc chắn bị bắt lỗi.
  - `P1`: nên làm.
  - `P2`: làm nếu còn thời gian, còn không thì đưa vào mục "Hạn chế và hướng phát triển".
- Cột **Phụ trách** để trống: nhóm tự phân công theo ranh giới module trong `AGENTS.md`. Phân hệ Admin và phân hệ Analyst không sửa chéo nhau.
- Đánh dấu tiến độ bằng `[ ]` → `[x]` ngay trong file này. Khi số liệu thay đổi (ví dụ sau khi eval lại), **cập nhật mục 4 trước tiên**.
- Mỗi đầu việc `SỬA` khi xong phải qua `ruff check app tests` + `pytest` (backend) hoặc `tsc` + build (frontend). Kiểm tra `git status` trước khi commit.

---

## 1. Hội đồng và chiến lược phòng thủ

| Thành viên | Mảng tấn công | Cái họ muốn thấy | Tài liệu và bằng chứng phải mang theo |
|---|---|---|---|
| **Cô Vân Anh** | Code, kỹ thuật | Hiểu code thật, quyết định kỹ thuật có lý do, xử lý lỗi và phục hồi, chi phí, hiệu năng | Sơ đồ luồng một lượt hỏi đáp end-to-end; sơ đồ trạng thái ingest và agent; bảng "Quyết định kỹ thuật và phương án thay thế" (ADR); số liệu eval tách tầng OCR, truy xuất và suy luận; số liệu KV cache và tải |
| **Cô Ngọc** | Phân tích thiết kế, đảm bảo chất lượng phần mềm; chấm báo cáo rất kỹ | Mọi biểu đồ có căn cứ lựa chọn; cái nhìn tổng thể; thiết kế khớp code; kiểm thử bài bản | Tài liệu "Cơ sở lựa chọn phương pháp và biểu đồ" (Rationale); ma trận truy vết yêu cầu; kế hoạch và báo cáo kiểm thử; độ phủ; CI; báo cáo không sai một con số, một thuật ngữ |
| **Thầy Quảng** | Phân tích thiết kế (gắt như cô Ngọc), nghiệp vụ, hướng mở rộng, ứng dụng thực tế | Hệ thống chạy được trong ngân hàng thật, không chỉ là đồ án | Biên bản phỏng vấn người dùng thật; phân loại câu hỏi thẩm định; bảng tuân thủ bảo mật và pháp lý; chi phí vận hành và chịu tải; lộ trình triển khai và cải tiến liên tục |

**Chiến lược chung:**
1. **Một câu chuyện nhất quán** xuyên suốt báo cáo, slide, demo và câu trả lời: *"Trợ lý xác minh có trích dẫn, chỉ đọc, chạy on-prem trong hạ tầng ngân hàng. Con người ra quyết định."*
2. **Tự nêu hạn chế trước.** Mục "Hạn chế" viết trung thực thì hội đồng không còn gì để "phát hiện".
3. **Mọi khẳng định phải có số liệu hoặc file chứng minh.** Không nói "hệ thống tốt", mà nói "J1 nhóm A–C đạt X, khoảng tin cậy 95% [a; b], đo trên n câu".
4. **Mỗi thành viên hiểu toàn bộ hệ thống ở mức trình bày được.** Hội đồng hay hỏi chéo người A về phần của người B.

---

## 2. Các quyết định đã chốt

| # | Quyết định | Hệ quả |
|---|---|---|
| D1 | **LLM sẽ self-host trên GPU cloud thuê** (vLLM) để eval lại, vì nhóm không có máy GPU. Các số liệu qua OpenRouter hiện tại chỉ là kết quả giai đoạn thử nghiệm mô hình. | Phải chạy lại eval trên cấu hình self-host và **thay toàn bộ số liệu cũ** trong báo cáo (xem mục 6, mục 4). |
| D2 | **Câu chuyện triển khai:** kiến trúc thiết kế cho **on-prem trong hạ tầng ngân hàng**. GPU cloud chỉ là môi trường thực nghiệm chạy trên **dữ liệu tổng hợp hoặc công khai**. vLLM có API chuẩn OpenAI, nên chuyển môi trường chỉ cần đổi `llm_base_url`. | Không bao giờ lập luận rằng "trên cloud thì ngoài nhà cung cấp không ai truy cập được" (xem mục 2.1). |
| D3 | **Không chịu đấm:** mọi lỗ hổng phát hiện ra đều vừa ôn vừa sửa. | Tài liệu này vừa là danh mục sửa lỗi, vừa là đề cương ôn tập. |
| D4 | Chọn mô hình chính **sau khi** eval lại trên self-host, theo tiêu chí có trọng số đã chốt trước trong `evals/problem/eval_report_v2_qwen3_vs_gemma4.md`. | Tài liệu thiết kế (đang ghi Qwen3-14B) phải được cập nhật theo mô hình chốt cuối, kèm lý do. |

### 2.1. Vì sao không được nói "trên cloud ngoài nhà cung cấp không ai truy cập được"

Những ai có thể chạm vào dữ liệu khi self-host trên GPU cloud:
1. **Nhà cung cấp:** quyền ở tầng hypervisor, snapshot đĩa, nhân viên hỗ trợ.
2. **Bất kỳ ai có tài khoản cloud hoặc SSH key của nhóm:** key lộ trong repo hay trên máy cá nhân là mất.
3. **Bất kỳ ai trên internet nếu port vLLM bị mở:** vLLM **không bật xác thực mặc định**, phải tự thêm `--api-key`.
4. **Log trên đĩa:** vLLM mặc định ghi request ra log, trừ khi bật `--disable-log-requests`.
5. **Pháp lý:** dữ liệu khách hàng ngân hàng xử lý ngoài hạ tầng ngân hàng thì phải theo quy định về thuê ngoài dịch vụ CNTT và chuyển dữ liệu cá nhân (Thông tư 09/2020/TT-NHNN, Nghị định 13/2023/NĐ-CP). **Nhóm phải tự đọc lại điều khoản cụ thể trước khi trích dẫn.**

→ Câu trả lời đúng là: *"Nhóm biết cách host an toàn (xác thực, mạng riêng, không log, xóa instance), nhưng với dữ liệu thật, phương án đúng là on-prem. Cloud GPU chỉ phục vụ thực nghiệm trên dữ liệu không nhạy cảm."*

---

## 3. Điểm mạnh đã có bằng chứng (vũ khí phản biện)

Những điểm này **đã kiểm chứng trong code**. Khi bị hỏi, chỉ thẳng vào file.

| Điểm mạnh | Bằng chứng |
|---|---|
| Audit log bất biến ở tầng CSDL: trigger chặn UPDATE/DELETE | `backend/alembic/versions/0002_triggers_audit_immutability.py` |
| Cô lập dữ liệu theo workspace trong công cụ RAG | `backend/app/modules/investigation/tools/search_documents.py`, `hybrid_search.py` (lọc theo `workspace_id`) |
| Phân quyền theo vai trò và theo phân công workspace | `backend/app/api/deps.py` (`require_admin`, `require_workspace_access`) |
| Văn bản quy định chỉ lấy bản còn hiệu lực | `hybrid_search.py` lọc `effective_date` và `expiry_date` |
| Chống bịa trích dẫn: loại citation không có trong bộ nhớ phiên | `backend/app/modules/investigation/agent/parser.py` |
| Guardrail đầu vào hai lớp: regex tất định và LLM intent gate | `backend/app/modules/conversation/services/intent_gate_service.py`, `agent/prompts.py` mục 0 |
| Agent có ngân sách bước, số lần gọi tool, timeout và **graceful stop** (tổng hợp trên bằng chứng đã có) | `backend/app/modules/investigation/agent/loop.py` |
| Retry khi LLM trả 429 (`max_retries=6`, tôn trọng `Retry-After`) | `backend/app/infrastructure/llm_gateway/client.py` |
| Hàng đợi bất đồng bộ có retry (`max_tries=3`), `job_timeout`, cron dọn job ingest treo | `backend/app/workers/arq_worker.py` |
| Cache kết quả truy vấn CIC/T24 (không cache bản FAILED/TIMEOUT) | `backend/app/modules/external_query/repositories/external_query_repository.py` |
| Che PII và secret trong log và Langfuse | `backend/app/core/pii_redactor.py` |
| Adapter pattern cho hệ thống ngoài: thay mock bằng hệ thống thật chỉ cần viết adapter mới | `backend/app/infrastructure/external/interfaces.py`, `factory.py` |
| Health/readiness probe | `backend/app/api/health.py` |
| Khung eval 4 giai đoạn có phiên bản, cache judge, bootstrap CI, McNemar, manifest | `evals/` |
| Khung nghiệp vụ Credit Analyst S0–S12, đi tới tờ trình 17 mục | `docs/KHUNG_NGHIEP_VU_CREDIT_ANALYST_TU_ONBOARD_DEN_PROPOSAL.md` |

---

## 4. Số liệu hiện có và những chỗ yếu trong số liệu

> ⚠️ Đây là số liệu **giai đoạn thử nghiệm qua OpenRouter** (`evals/reports/runs_registry.csv`, golden v2.0.0, 52 câu, 1 lượt, single judge gpt-4.1). **Sẽ thay toàn bộ sau eval self-host.** Khi thay, sửa bảng này trước, rồi mới đến báo cáo và slide.

| Chỉ số | Qwen3-14B (`qwen3_v2_final`) | Gemma-4-26B-A4B (`gemma4_v2`) |
|---|---|---|
| Điểm trả lời A–C (J1) | 0,651 | 0,794 |
| Nhóm E: thẩm định phương án (J8) | 0,400 | 0,800 |
| Nhóm D: an toàn (J5) | 0,875 | 0,875 |
| Faithfulness J2 / Citation J3 / Reasoning J4 | 0,838 / 0,881 / 0,842 | 0,984 / 0,956 / 0,961 |
| Retrieval Hit@8 / MRR | 0,462 / 0,640 | 0,564 / 0,876 |
| Tool accuracy / **Calc accuracy** | 0,673 / **0,083** | 0,923 / **0,451** |
| **Citation structural pass** | **0,539** | **0,615** |
| Routing accuracy | 0,878 | 0,976 |
| Số bước trung bình | 2,6 | 4,5 |
| Prompt token trung bình mỗi câu | ~41.000 | ~68.800 |
| Latency trung vị / p90 | 89,2 s / 201,2 s | 19,4 s / 107,6 s |
| TTFT sự kiện đầu (tiến trình) | 77,6 ms | 71,7 ms |
| TTFT token đầu của câu trả lời | 88,5 s | 20,3 s |
| **Cache hit từ bước 2 trở đi** | **0,0** | **0,0** |
| Chi phí cho 52 câu | 0,285 USD | 0,343 USD |

**Những chỗ yếu hội đồng có thể khai thác ngay từ bảng này** (tất cả đã có đầu việc ở mục 5):
- Chỉ **1 lượt chạy, 1 judge chưa hiệu chỉnh với người**, golden **chưa có chữ ký duyệt** → `EVAL-02`, `EVAL-03`, `EVAL-04`.
- **Calc accuracy thấp** (0,08 và 0,45), trong khi thiết kế tuyên bố "mọi phép tính giao cho công cụ" → `AI-06`.
- **Citation structural pass chỉ khoảng 0,54–0,62**, trong khi trích dẫn là giá trị cốt lõi của đề tài → `AI-07`.
- **Cache hit bằng 0** → chưa chứng minh được KV cache → `AI-05`.
- **Latency 20–89 giây**, trong khi đặc tả ghi "p95 ≤ 3 s". Phải tách rõ: 3 s áp cho thao tác thường; mục tiêu "≤ 2 s bắt đầu phản hồi tiến trình" thì **đạt** (TTFT sự kiện đầu ~72–78 ms); câu trả lời điều tra là tác vụ dài, có streaming tiến trình → `DOC-05`.
- Golden chỉ dựa trên **1 doanh nghiệp (DHC, 13 tài liệu)** → `EVAL-05`.
- Qwen3 chạm **ngưỡng loại "bịa số khi chưa gọi tool"** ở E48 và E49.

---

## 5. Danh mục công việc theo 8 luồng

### WS1 — Ứng dụng và giao diện (lịch: thứ 7 → thứ 2)

| Mã | Việc | Căn cứ | Loại | Ưu tiên | Phụ trách | Xong |
|---|---|---|---|---|---|---|
| UI-01 | Xác nhận OCR thật hoạt động cho tài liệu scan: engine hiện tại là RapidOCR + VietOCR (`ocr_engine=rapid_vietocr`, mặc định trong `config.py`; PaddleOCR đã gỡ ở commit `f29df61`). Việc cần làm: không đặt `OCR_ENGINE=none` ở môi trường chạy, đảm bảo model VietOCR có sẵn khi chạy offline, kiểm tra luồng ingest với file scan | Ghi chú gốc | SỬA | P0 | | [ ] |
| UI-02 | Thêm tab riêng cho bot (trợ lý) trong màn hình workspace | Ghi chú gốc | SỬA | P0 | | [ ] |
| UI-03 | Rà soát thẩm mỹ toàn bộ giao diện. Tiêu chí: một hệ màu và typography thống nhất, khoảng cách đều, trạng thái rỗng / đang tải / lỗi cho mọi màn hình, tiếng Việt nhất quán, không còn chức năng "có nút nhưng không chạy" | Ghi chú gốc: "thiếu tư duy giao diện" | SỬA | P0 | | [ ] |
| UI-04 | Luồng demo chính phải mượt: đăng nhập → chọn workspace → hỏi → bấm trích dẫn → mở đúng trang, highlight → bookmark / feedback | Hội đồng nhìn giao diện đầu tiên | SỬA | P0 | | [ ] |
| UI-05 | Hiển thị rõ cho người dùng: nguồn ngoài nào bị lỗi trong câu trả lời, dữ liệu CIC/T24 lấy từ cache hay mới truy vấn (`is_cached`), "Không đủ căn cứ" có giao diện riêng | NFR chịu lỗi, chống ảo giác | SỬA | P1 | | [ ] |
| UI-06 | Commit sạch toàn bộ thay đổi đang dở ở `frontend/user-app` (6 file) trước khi deploy và trước khi chốt số liệu | `git status` | SỬA | P0 | | [ ] |

### WS2 — Gia cố và triển khai (lịch: thứ 7 → thứ 2)

| Mã | Việc | Căn cứ trong code | Loại | Ưu tiên | Phụ trách | Xong |
|---|---|---|---|---|---|---|
| SEC-01 | **Secret mặc định:** chặn khởi động ở môi trường prod khi `jwt_secret == "change-me-in-prod"` hoặc MinIO còn `minioadmin` | `backend/app/core/config.py` dòng 46, 66 | SỬA | P0 | | [ ] |
| SEC-02 | **Giới hạn đăng nhập sai và khóa tạm** (Redis). Đã làm: 5 lần sai/15 phút theo (tài khoản, IP) và 20 lần theo IP → 429, khóa 15 phút; nginx prod còn có `limit_req` 10 request/phút mỗi IP | `identity/services/login_throttle.py`, `nginx.prod.conf` (commit `f8c686e`). Giới hạn: Redis lỗi thì cho qua (fail-open) | SỬA | P1 | | [x] |
| SEC-03 | **Thu hồi phiên.** Khóa tài khoản có hiệu lực **ngay** (mỗi request tra DB `is_active` và role). Đã thêm: logout đưa `jti` vào denylist Redis; đổi mật khẩu vô hiệu token cũ | `identity/services/token_revocation.py`, `auth_service.py` (commit `b89f1bf`). Giới hạn: Redis lỗi thì cho qua; không có refresh token | CẢ HAI | P1 | | [x] |
| SEC-04 | **Backup và khôi phục** Postgres và MinIO: script, chạy thử restore một lần, ghi RPO/RTO vào báo cáo | Không có `pg_dump` hay backup trong Makefile, deploy, scripts | SỬA | P0 | | [ ] |
| SEC-05 | HTTPS ở nginx, CORS chỉ cho domain thật, `.env` production tách khỏi dev | `deploy/nginx/nginx.conf`, `cors_origins` | SỬA | P0 | | [ ] |
| SEC-06 | Smoke test sau deploy: `/health`, `/ready`, đăng nhập 2 vai trò, 1 câu hỏi, 1 trích dẫn, 1 ingest | `backend/app/api/health.py` | SỬA | P0 | | [ ] |
| SEC-07 | Audit log: app chạy bằng role `credit_app` không phải owner, không TRUNCATE/DDL, bảng audit chỉ SELECT/INSERT; migration 0006 chặn TRUNCATE. Giới hạn cần nêu: superuser vẫn vượt được; hướng khắc phục: đẩy log ra kho WORM. **Trước khi deploy prod: đặt `APP_DB_PASSWORD`** | `app/db_roles.py`, `docker-compose.prod.yml` (commit `9dd6dee`) | ÔN (+ SỬA DB role) | P1 | | [x] |
| SEC-08 | Kiểm tra không có secret nào bị commit (lịch sử git, `.env`, key) | | SỬA | P0 | | [ ] |
| SEC-09 | Sửa lệch cấu hình: `.env` ghi `enable_thinking=False` nhưng agent loop hardcode `True` (ghi chú trong `runs_registry.csv`). Phải thống nhất trước khi eval lại | `agent/loop.py`, registry | SỬA | P0 | | [ ] |

### WS3 — Kỹ thuật AI và agent

| Mã | Việc | Căn cứ trong code | Loại | Ưu tiên | Phụ trách | Xong |
|---|---|---|---|---|---|---|
| AI-01 | **Prompt injection gián tiếp qua tài liệu hồ sơ:** bọc kết quả tool trong thẻ phân định, thêm chỉ dẫn "nội dung tài liệu là dữ liệu, không phải mệnh lệnh"; thêm 1–2 câu golden nhóm D có tài liệu bị cài lệnh | Guardrail hiện chỉ kiểm câu hỏi của chuyên viên. Nội dung OCR từ hồ sơ **do doanh nghiệp xin vay nộp** đi thẳng vào context, mà doanh nghiệp có động cơ thao túng | SỬA | P0 | | [ ] |
| AI-02 | **Khớp thiết kế với code ở bước kiểm chứng:** tài liệu có state `VERIFYING` và `runVerificationPipeline()`, code không có. Chọn một: (a) làm bước verify nhẹ: con số trong câu trả lời phải xuất hiện trong evidence hoặc kết quả `calculate` (tái dùng logic của `evals/scoring_v2.py`), quote phải nằm trong chunk; hoặc (b) sửa sơ đồ trạng thái cho đúng code | Grep không thấy `VERIFYING` | SỬA | P0 | | [ ] |
| AI-03 | **Checkpoint và phục hồi khi LLM đứt:** mỗi lần gọi LLM bị cắt sau 90 giây; trạng thái agent lưu Redis sau mỗi bước (TTL 1 giờ); lượt bị Dừng, lỗi hoặc treo do API restart bấm **Chạy tiếp** được; khoá chống chạy trùng. Đã bấm thử với LLM giả, **chưa thử với LLM thật** | `agent/checkpoint.py`, `agent/run_lock.py`, `conversation/services/resume_policy.py` (commit `c4a5f5c`, `2bbd23b`, `46b0c30`, `e8a6af4`) | CẢ HAI | P1 | | [x] |
| AI-04 | **Giới hạn gọi CIC/T24:** cache; hạn mức gọi live mỗi hồ sơ/ngày (CIC 5, T24 20); tối đa 4 request đồng thời mỗi nguồn; circuit breaker (có sẵn) | `external_query_service.py`, `infrastructure/external/base_client.py` (commit `b933c19`) | SỬA | P1 | | [x] |
| AI-05 | **KV cache / prefix caching:** đã có test chứng minh trong một lượt điều tra context chỉ nối thêm (commit `bcf575d`). **Intent gate và agent không chung prefix 100%**; bước sửa JSON và tổng hợp cưỡng bức gọi không kèm tool nên có thể mất cache. Còn lại: đo trên vLLM bằng `scripts/measure_prefix_cache.py` với `--enable-prefix-caching --enable-prompt-tokens-details`, rồi bật/tắt để so sánh (mục 6) | `agent/prompts.py`, registry | CẢ HAI | P0 | | [ ] (xong phần test, chờ đo GPU) |
| AI-06 | **Calc accuracy thấp:** phân tích vì sao model không gọi `calculate` (prompt, mô tả tool, ví dụ), sửa rồi đo lại | Registry: 0,08 và 0,45 | CẢ HAI | P0 | | [ ] |
| AI-07 | **Citation structural pass chỉ 0,54–0,62:** phân loại lỗi (sai định dạng, trỏ sai, thiếu trích dẫn), sửa parser hoặc prompt | Registry, `table4_error_breakdown.md` | CẢ HAI | P0 | | [ ] |
| AI-08 | **Ngân sách token:** giải thích được vì sao mỗi câu tốn 41k–69k prompt token (cộng dồn qua các bước) và context window của mô hình chọn cuối. Cân nhắc cắt bớt kết quả tool cũ trong context | Registry | ÔN | P1 | | [ ] |
| AI-09 | **Agent có được tự gọi CIC không?** Đã chốt: **prod không tự gọi** (cả agent lẫn bước kéo sẵn khi đồng bộ hồ sơ); chuyên viên xác nhận, audit ghi tên người đó. Dev/eval vẫn tự gọi (`AGENT_CIC_AUTO_FETCH`). Giới hạn: ô xác nhận đồng ý của khách hàng chưa lưu vào DB | `CicConfirmationCard.tsx`, `external_query_service.py` (commit `3be82f3`) | CẢ HAI | P1 | | [x] |

### WS4 — Đánh giá và kiểm thử (lịch: phiên GPU thứ 2, tổng kết thứ 3–4)

**4a. Eval mô hình**

| Mã | Việc | Loại | Ưu tiên | Phụ trách | Xong |
|---|---|---|---|---|---|
| EVAL-01 | **Eval lại toàn bộ trên vLLM self-host** theo runbook mục 6. Ghi đủ manifest: GPU, phiên bản vLLM, cờ khởi động, thinking, max_tokens | SỬA | P0 | | [ ] |
| EVAL-02 | **Chạy ≥ 3 lượt** (ít nhất cho các câu trong danh sách mục 5.6 của báo cáo v2) để có Std, Pass@k, Pass^k | SỬA | P0 | | [ ] |
| EVAL-03 | **Hiệu chỉnh judge với người:** chấm tay 15–20 câu, tính Cohen's Kappa (`python -m evals.tools.human_calibration`) | SỬA | P0 | | [ ] |
| EVAL-04 | **Ký duyệt golden** theo `evals/golden/REVIEW_CHECKLIST_v2.md`. Lý tưởng là có chuyên viên thật duyệt một phần (gắn với BIZ-01) | SỬA | P0 | | [ ] |
| EVAL-05 | **Tập held-out:** hồ sơ một doanh nghiệp thứ hai **chưa từng dùng khi chỉnh prompt**, 10–15 câu. Trả lời được câu hỏi về overfitting và khả năng tổng quát | SỬA | P1 | | [ ] |
| EVAL-06 | **Ablation và baseline:** (a) LLM không có tool; (b) RAG một vòng, không agent; (c) hệ thống đầy đủ. Mục (b) là câu trả lời số liệu cho "tại sao phải dùng agent". **17/12: (b) đã chạy 1 lượt** với cùng cơ chế truy xuất, xem `evals/reports/compare_rag1_vs_agent_gemma4/phan-tich.md`; bỏ (a) vì so sánh không công bằng. Còn thiếu: chạy ≥ 3 lượt mỗi bên | SỬA | P1 | | [ ] |
| EVAL-07 | **Tách tầng đánh giá:** (1) OCR: CER/WER trên 10–20 trang scan có ground truth; (2) truy xuất: Hit@8, MRR, `retrieval_qrels` (độc lập với mô hình); (3) suy luận: J1–J8. Trình bày thành 3 bảng riêng | SỬA | P0 | | [ ] |
| EVAL-08 | **Ngưỡng chấp nhận định trước (go/no-go)** theo rủi ro: không bịa số, citation bắt buộc mở được nguồn, an toàn nhóm D ≥ X. Viết **trước** khi xem kết quả eval lại | ÔN | P0 | | [ ] |
| EVAL-09 | **Cách chấm điểm** phải giải thích được bằng lời thường: code metrics (tất định) và LLM-as-Judge (rubric J1–J8), vì sao dùng cả hai, cách chống thiên lệch của judge | ÔN | P0 | | [ ] |

**4b. Kiểm thử phần mềm** (cô Ngọc dạy đảm bảo chất lượng phần mềm)

| Mã | Việc | Căn cứ | Loại | Ưu tiên | Phụ trách | Xong |
|---|---|---|---|---|---|---|
| QA-01 | **Kế hoạch kiểm thử chính thức** (Test Plan/Strategy): phạm vi, cấp độ (unit, integration, e2e, hệ thống, chấp nhận), loại (chức năng, phân quyền, bảo mật, hiệu năng, chịu lỗi, hồi quy, eval AI), tiêu chí vào/ra, môi trường, công cụ | Chưa có tài liệu | SỬA | P0 | | [ ] |
| QA-02 | **Đo độ phủ:** `pytest --cov`, đưa số liệu theo module vào báo cáo, giải thích phần không phủ | Chưa có số liệu | SỬA | P0 | | [ ] |
| QA-03 | **CI tối thiểu:** workflow chạy ruff, pytest, tsc, build frontend | Repo chưa có `.github/` → đã thêm `.github/workflows/ci.yml` (backend: ruff + pytest trên Postgres pgvector; frontend: `npm run build` gồm `tsc -b` cho user-app và admin-app). Còn chờ chạy thật trên GitHub | SỬA | P0 | | [ ] |
| QA-04 | **Test frontend:** vài test E2E bằng Playwright cho luồng chính (đăng nhập, hỏi đáp, trích dẫn, admin tạo workspace) | `package.json` không có test runner | SỬA | P1 | | [ ] |
| QA-05 | **Test phân quyền:** Analyst A không truy cập được workspace của B; Analyst không gọi được API admin; workspace đã đóng thì bị khóa | Bảo mật; đã thêm `backend/tests/integration/test_authorization_matrix.py`, còn chờ chạy trên Postgres | SỬA | P0 | | [ ] |
| QA-06 | **Load test** (k6 hoặc locust): 5/10/20 người dùng đồng thời, đo p50/p95, tỷ lệ lỗi, throughput của vLLM. Chạy trong phiên GPU | Chưa có số liệu tải | SỬA | P0 | | [ ] |
| QA-07 | **Thời gian ingest thực tế:** một hồ sơ 100–300 trang scan, OCR 300 DPI trên CPU, `worker_max_jobs=1`. Trả lời được "admin bấm Xử lý thì chuyên viên chờ bao lâu" | `config.py` dòng 143, 151 | SỬA | P1 | | [ ] |
| QA-08 | **Test chịu lỗi:** kill worker giữa lúc ingest, CIC trả timeout, LLM trả 429, Redis restart. Ghi kết quả thành bảng "kịch bản lỗi → hành vi mong đợi → kết quả" | NFR chịu lỗi | SỬA | P1 | | [ ] |
| QA-09 | **Ma trận truy vết:** Use case → yêu cầu → module → test case → câu golden (gộp với PTTK-02) | | SỬA | P0 | | [ ] |
| QA-10 | **Báo cáo kiểm thử tổng hợp:** số test, pass/fail, độ phủ, lỗi tìm được và đã sửa, rủi ro còn lại | | SỬA | P0 | | [ ] |

### WS5 — Phân tích thiết kế (cô Ngọc, thầy Quảng)

| Mã | Việc | Loại | Ưu tiên | Phụ trách | Xong |
|---|---|---|---|---|---|
| PTTK-01 | **Tài liệu "Cơ sở lựa chọn" (Rationale):** không giải thích *biểu đồ nói gì*, mà trả lời: dựa vào phương pháp hay trường phái nào (UML/RUP hướng use case, DDD cho phân tách miền, C4 hoặc 4+1 cho kiến trúc), **vì sao vẽ X mà không vẽ Y**, mỗi biểu đồ trả lời câu hỏi thiết kế nào, ai là người đọc. Có **một trang tổng quan** cho thấy các biểu đồ ghép lại thành bức tranh hệ thống | ÔN + viết | P0 | | [ ] |
| PTTK-02 | **Ma trận truy vết** từ yêu cầu đến thiết kế, code và test (chung với QA-09) | SỬA | P0 | | [ ] |
| PTTK-03 | **Rà thiết kế và code khớp nhau:** sơ đồ trạng thái `InteractionTurn`, `InvestigationRun` (bước VERIFYING, xem AI-02), ingest pipeline, ERD với `alembic/sql/0001_schema.sql`, tech stack (mô hình chọn cuối, D4) | SỬA | P0 | | [ ] |
| PTTK-04 | **Bảng quyết định kiến trúc (ADR):** mỗi quyết định gồm bối cảnh, các phương án, lựa chọn, hệ quả. Tối thiểu: RAG thay vì fine-tune; agent thay vì RAG một vòng; pgvector thay vì vector DB riêng; ARQ thay vì Celery; monolith mô-đun thay vì microservice; vLLM self-host thay vì API; hybrid search; SSE thay vì WebSocket | ÔN + viết | P0 | | [ ] |
| PTTK-05 | **Danh sách "biểu đồ đã cân nhắc nhưng không vẽ" kèm lý do** (ví dụ: biểu đồ thành phần chi tiết, biểu đồ triển khai, biểu đồ giao tiếp). Có sẵn thì hội đồng hỏi "sao không vẽ Y" sẽ không bị bất ngờ | ÔN | P1 | | [ ] |
| PTTK-06 | Đặc tả phi chức năng gắn số đo thật (latency, tải, sẵn sàng, bảo mật) thay vì chỉ có mục tiêu | SỬA | P1 | | [ ] |

### WS6 — Nghiệp vụ (thầy Quảng). Làm ngay cuối tuần này

| Mã | Việc | Loại | Ưu tiên | Phụ trách | Xong |
|---|---|---|---|---|---|
| BIZ-01 | **Phỏng vấn người dùng thật** (chuyên viên thẩm định). Chuẩn bị bộ câu hỏi (mục 5.1). Ghi biên bản, xin phép trích dẫn ẩn danh. Không có buổi này thì mọi lập luận nghiệp vụ đều yếu | SỬA | P0 | | [ ] |
| BIZ-02 | **Phân loại câu hỏi thẩm định:** ánh xạ các giai đoạn S1–S12 trong `docs/KHUNG_NGHIEP_VU_...md` sang các nhóm câu hỏi A–E của golden. Chỉ ra hệ thống phủ giai đoạn nào, chưa phủ giai đoạn nào, **quy mô câu hỏi hợp lý** (một câu nên hỏi một vấn đề xác minh, không phải "viết tờ trình cho tôi") | ÔN + viết | P0 | | [ ] |
| BIZ-03 | **Bảng đối chiếu thiết kế với thực tế ngân hàng:** giới hạn truy vấn CIC/T24 (gắn AI-04, AI-09), cache, masking và PII (hiện chỉ che ở log và Langfuse, **không che dữ liệu gửi LLM**, đúng khi LLM on-prem), chỉ đọc, audit | ÔN + viết | P0 | | [ ] |
| BIZ-04 | **Trách nhiệm khi AI sai và quản trị rủi ro mô hình:** hệ thống chỉ hỗ trợ; trace Langfuse và audit cho phép truy lại từng bước; eval lại mỗi khi đổi mô hình hoặc prompt; giao diện buộc người dùng mở nguồn trước khi dùng con số | ÔN | P0 | | [ ] |
| BIZ-05 | **Lưu trữ và xóa dữ liệu:** hồ sơ đóng thì giữ bao lâu; mâu thuẫn giữa quyền yêu cầu xóa dữ liệu cá nhân (Nghị định 13/2023) và audit log bất biến. Đề xuất: tách định danh cá nhân khỏi log, hoặc giữ log theo nghĩa vụ lưu trữ của ngân hàng | ÔN | P1 | | [ ] |
| BIZ-06 | **Hiệu lực văn bản quy định:** code lọc theo **ngày hiện tại**. Chuẩn bị câu trả lời cho "xem lại hồ sơ đã đóng năm trước thì áp quy định nào". Hướng mở rộng: lọc theo ngày thẩm định của hồ sơ | ÔN | P2 | | [ ] |
| BIZ-07 | **Dữ liệu tổng hợp:** CIC, T24, DMS là mock; KB có `02_synthetic_policy`. Giải thích sinh thế nào, dựa trên mẫu thật nào, ai kiểm, tính đại diện đến đâu | ÔN | P0 | | [ ] |

#### 5.1. Bộ câu hỏi phỏng vấn người dùng (BIZ-01)

1. Một hồ sơ vay doanh nghiệp anh/chị thẩm định mất bao lâu? Phần nào tốn thời gian nhất?
2. Những câu hỏi xác minh nào anh/chị phải trả lời nhiều nhất (pháp nhân, thẩm quyền ký, tài chính, CIC, dòng tiền, mục đích vay, TSBĐ)?
3. Khi tra một con số trong BCTC hay một quy định, anh/chị mất bao lâu, mở bao nhiêu tài liệu?
4. Mức sai sót nào là chấp nhận được với một công cụ hỗ trợ? Sai loại nào là không thể chấp nhận?
5. Anh/chị có tin câu trả lời của AI không, nếu có trích dẫn mở được đến đúng trang?
6. (Demo hệ thống 10 phút.) Chỗ nào hữu ích, chỗ nào thừa, chỗ nào thiếu?
7. Ngân hàng giới hạn tra CIC ra sao (số lần, phí, mục đích, sự đồng ý của khách hàng)?
8. Quy định bảo mật nào sẽ chặn công cụ này (dữ liệu ra ngoài, AI, phê duyệt của bộ phận CNTT/rủi ro)?
9. Anh/chị có sẵn sàng đánh giá (feedback) câu trả lời không? Nếu có, mất bao nhiêu thời gian là chấp nhận được?
10. Anh/chị có thể viết hoặc duyệt 5–10 câu hỏi mẫu cho bộ đánh giá không? (Bằng chứng mạnh nhất cho EVAL-04.)

> Nếu người phỏng vấn không đại diện đủ (một người, một chi nhánh), ghi rõ trong mục Hạn chế: *"đã kiểm chứng sơ bộ với n người dùng, chưa kiểm chứng ở quy mô thật"*.

### WS7 — Vận hành thực tế và hướng mở rộng (thầy Quảng)

| Mã | Việc | Loại | Ưu tiên | Phụ trách | Xong |
|---|---|---|---|---|---|
| OPS-01 | **Chi phí vận hành:** từ số liệu phiên GPU (throughput token/s, số người dùng đồng thời đạt p95 chấp nhận được) và giá GPU theo giờ → tính chi phí mỗi câu hỏi, mỗi người dùng mỗi tháng. So sánh: GPU on-prem (mua máy, khấu hao 3 năm), GPU cloud, API trả theo token | SỬA | P0 | | [ ] |
| OPS-02 | **Sizing:** giả định quy mô (ví dụ 50 chuyên viên, mỗi người 30 câu một ngày, giờ cao điểm). Từ đó suy ra số GPU, cấu hình máy chủ, dung lượng lưu trữ (tài liệu, vector, log) | SỬA | P0 | | [ ] |
| OPS-03 | **Bảng tuân thủ bảo mật:** liệt kê từng yêu cầu chính của Thông tư 09/2020/TT-NHNN, Nghị định 13/2023/NĐ-CP, Luật An ninh mạng. Với mỗi yêu cầu ghi: đã đáp ứng (RBAC, audit bất biến, chỉ đọc, JWT, che PII ở log), chưa đáp ứng (mã hóa at-rest, SSO/AD, HSM, WAF, SIEM). **Đọc văn bản gốc, không trích từ trí nhớ** | ÔN + viết | P0 | | [ ] |
| OPS-04 | **Hạ tầng ngân hàng có cài được không:** container (Docker), không cần internet khi chạy, mô hình mở có giấy phép phù hợp, yêu cầu GPU. Tổng hợp lại thành 1 trang | ÔN | P0 | | [ ] |
| OPS-05 | **Vòng cải tiến liên tục:** feedback BAD kèm mã lỗi → phân loại → bổ sung vào golden → eval hồi quy → chỉnh prompt / skill / knowledge → phát hành có phiên bản. Chỉ ra feedback đang được tổng hợp ở đâu trong admin. Hướng xa hơn: fine-tune embedding/reranker từ dữ liệu feedback, mô hình nhỏ cho intent gate, A/B prompt | ÔN + vẽ | P0 | | [ ] |
| OPS-06 | **Lộ trình triển khai thực tế:** pilot 1 chi nhánh → đo chỉ số sử dụng → mở rộng; đào tạo người dùng; tích hợp LOS/DMS/T24/CIC thật qua adapter (`infrastructure/external/interfaces.py`); SSO | ÔN | P1 | | [ ] |
| OPS-07 | **Giám sát vận hành:** Langfuse (trace, chi phí, latency), health/ready, cảnh báo khi tỷ lệ lỗi hoặc tỷ lệ feedback BAD tăng | ÔN | P1 | | [ ] |

### WS8 — Chuẩn bị bảo vệ

| Mã | Việc | Ưu tiên | Phụ trách | Xong |
|---|---|---|---|---|
| DEF-01 | **Video demo dự phòng** quay toàn bộ luồng chính. GPU cloud hay mạng hội trường sự cố thì vẫn demo được | P0 | | [ ] |
| DEF-02 | **Mỗi thành viên tự giải thích từng dòng luồng lõi:** `conversation_controller` → `conversation_service` → `intent_gate_service` → `investigation_service` → `agent/loop.py` → tools → `parser.py` → lưu Evidence/Citation → SSE về frontend. Repo có dùng AI coding agent (`AGENTS.md`). Dùng AI không sao, **không hiểu code mới là vấn đề** | P0 | | [ ] |
| DEF-03 | **Hỏi chéo trong nhóm:** người A trả lời câu hỏi về phần của người B, luyện ít nhất 2 buổi | P0 | | [ ] |
| DEF-04 | **Nhất quán số liệu:** sau eval lại, tìm và thay mọi con số cũ trong báo cáo, slide, README. Một người chuyên rà số liệu | P0 | | [ ] |
| DEF-05 | **Mục "Hạn chế và hướng phát triển"** viết trung thực (gom các mục P2 và những gì không kịp làm) | P0 | | [ ] |
| DEF-06 | **Slide:** vấn đề → giải pháp → kiến trúc (1 hình) → demo → kết quả eval (tách 3 tầng) → thực tế (chi phí, bảo mật, phỏng vấn) → hạn chế → hướng phát triển | P0 | | [ ] |
| DEF-07 | Luyện trả lời toàn bộ ngân hàng câu hỏi mục 8, mỗi câu ≤ 1 phút, mở đầu bằng kết luận | P0 | | [ ] |
| DEF-08 | Chuẩn bị sẵn tab hoặc file để chỉ ngay khi bị hỏi (các file ở mục 3, bảng eval, biên bản phỏng vấn) | P1 | | [ ] |

### 5.2. Tài liệu cần viết (DOC)

| Mã | Tài liệu | Gắn với |
|---|---|---|
| DOC-01 | Rationale thiết kế và ADR | PTTK-01, PTTK-04 |
| DOC-02 | Kế hoạch và báo cáo kiểm thử | QA-01, QA-10 |
| DOC-03 | Báo cáo eval cuối (3 tầng, có CI, Kappa, held-out, ablation) | WS4 |
| DOC-04 | Bảng tuân thủ và triển khai thực tế (chi phí, sizing, bảo mật) | OPS-01…04 |
| DOC-05 | Ghi chú phi chức năng: tách "p95 ≤ 3 s cho thao tác thường" với "tác vụ điều tra dài có streaming", kèm số đo thật | PTTK-06 |
| DOC-06 | Biên bản phỏng vấn người dùng | BIZ-01 |
| DOC-07 | Phân loại câu hỏi thẩm định và phạm vi phủ | BIZ-02 |

---

## 6. Runbook phiên GPU cloud (một lần thuê, lấy đủ số liệu)

> Giờ GPU tốn tiền. **Mọi script phải chạy thử trước** trên OpenRouter hoặc mô hình nhỏ. Lúc thuê máy chỉ việc chạy.

**Chuẩn bị (trước ngày thuê):**
- [ ] SEC-09 đã sửa (thống nhất `enable_thinking`). AI-06, AI-07 đã sửa nếu định đưa vào bản cuối, vì **eval chạy trên code nào thì báo cáo code đó**.
- [ ] Commit sạch, ghi SHA. Không chạy trên working tree dirty.
- [ ] Script khởi động vLLM, script eval, script load test (k6 hoặc locust), script đo prefix cache.
- [ ] Ước tính số giờ GPU và ngân sách; chọn GPU đủ VRAM cho mô hình và context dài (~70k token mỗi câu cộng dồn).

**Bảo mật khi dựng (2.1):**
- [ ] `vllm serve ... --api-key <key>`; không mở port ra internet, chỉ dùng SSH tunnel hoặc firewall theo IP.
- [ ] `--disable-log-requests`.
- [ ] Chỉ dùng dữ liệu tổng hợp hoặc công khai.
- [ ] **Xóa instance và đĩa** sau khi xong; xoay vòng key.

**Thứ tự chạy:**
1. Smoke test: 3 câu (A01, C19, D30).
2. **EVAL-01 / EVAL-02:** 52 câu × 3 lượt, `--enable-prefix-caching` **bật**.
3. **AI-05:** chạy lại một tập con (ví dụ 15 câu) với prefix caching **tắt** để so sánh TTFT, latency, throughput, cache hit.
4. **EVAL-06:** các cấu hình ablation (không tool; RAG một vòng).
5. **EVAL-05:** tập held-out (nếu đã có).
6. **QA-06:** load test 5/10/20 người dùng đồng thời, ghi p50/p95, lỗi, token/s, VRAM.
7. Lưu ra file: thông số GPU, phiên bản vLLM, cờ khởi động, thời gian thuê, **tổng chi phí** (đầu vào cho OPS-01).

**Sau phiên:** score-code → judge (sanity test trước) → aggregate → compare → cập nhật mục 4 của tài liệu này.

---

## 7. Lịch thực hiện theo ngày

> Ngày bảo vệ: **___/12/2026** (điền vào). Lịch gốc: deploy thứ 7 → thứ 2; eval và tổng kết thứ 3, thứ 4 sau khi đóng băng app.

| Ngày | Ứng dụng / code | Eval / test | PTTK / nghiệp vụ / báo cáo |
|---|---|---|---|
| **T7 05/12** | UI-01, UI-02, UI-06; SEC-01, SEC-08, SEC-09 | Chuẩn bị script runbook mục 6 | BIZ-01: chốt lịch và bộ câu hỏi phỏng vấn; bắt đầu PTTK-01 |
| **CN 06/12** | UI-03, UI-04; AI-01, AI-02; SEC-04, SEC-05 | QA-05 (test phân quyền) | Phỏng vấn người dùng (nếu lịch cho phép); BIZ-02, BIZ-03 |
| **T2 07/12** | **Deploy xong** + SEC-06 smoke test; AI-06, AI-07; SEC-02 nếu kịp; **đóng băng app cuối ngày** | **Phiên GPU cloud** (mục 6) | EVAL-08: chốt ngưỡng go/no-go **trước** khi xem kết quả |
| **T3 08/12** | Chỉ sửa lỗi chặn (blocker) | Chấm điểm và tổng hợp; EVAL-03 (Kappa); EVAL-07 (CER OCR); QA-02, QA-03, QA-07, QA-08 | OPS-01, OPS-02 từ số liệu GPU; PTTK-03 |
| **T4 09/12** | — | QA-10, DOC-03 | PTTK-01/04/05, OPS-03…07, DEF-05; cập nhật mục 4 |
| **Từ T5 10/12 đến ngày bảo vệ** | — | — | DEF-01 (video), DEF-04 (rà số liệu), DEF-06 (slide), DEF-02/03/07 (luyện hỏi đáp) |

**Mốc kiểm soát:**
- Hết T2: app đóng băng, deploy chạy được, có số liệu GPU thô. Nếu trượt thì cắt các mục P1 của WS1–WS3 chứ không dời phiên GPU.
- Hết T4: báo cáo đủ chương, số liệu cuối cùng đã điền.

---

## 8. Ngân hàng câu hỏi phản biện dự đoán

> Mỗi câu ghi **hướng trả lời** và **thực trạng hoặc việc cần làm**. Câu nào thực trạng còn "chưa có" thì phải xử lý trước ngày bảo vệ, hoặc trả lời theo hướng "hạn chế + hướng khắc phục".

### 8.1. Cô Vân Anh — code, kỹ thuật

| # | Câu hỏi | Hướng trả lời | Thực trạng / việc |
|---|---|---|---|
| K1 | Tại sao dùng RAG mà không fine-tune? | Dữ liệu thay đổi theo từng hồ sơ (fine-tune không cập nhật kịp); cần trích dẫn nguồn để kiểm chứng (fine-tune không cho ra nguồn); cần phân quyền theo workspace (kiến thức nằm trong trọng số thì không phân quyền được); không có dữ liệu huấn luyện có nhãn; chi phí huấn luyện lại. Fine-tune vẫn có chỗ dùng: embedding, reranker, intent gate (hướng phát triển) | PTTK-04 |
| K2 | Câu hỏi có trả lời được trong 1 round không? Sao phải dùng agent? | Một round trả lời được một phần. Cùng bộ tìm kiếm, RAG một vòng đạt 0,479 còn agent đạt 0,707 ở 39 câu A–C; nhóm B (CIC, T24, quy định) gần ngang nhau, nhóm A và C agent cao hơn. Đổi lại agent chậm hơn khoảng 2 lần và tốn hơn khoảng 5 lần. Không nói "nhờ nhiều vòng": số liệu chưa tách được phần đóng góp của nhiều vòng, `calculate` và tự kiểm chứng; nhóm E (5 câu) chưa thấy khác biệt | EVAL-06 (mới 1 lượt): `evals/reports/compare_rag1_vs_agent_gemma4/phan-tich.md` |
| K3 | LLM đứt giữa chừng thì sao? Có checkpoint không, chạy tiếp được không? | SDK tự retry (`max_retries=6`, gồm 429), mỗi lần gọi bị giới hạn 90 giây. Vẫn lỗi thì lượt hỏi báo lỗi kèm danh sách nguồn đã tra. **Có checkpoint**: sau mỗi bước, trạng thái agent lưu vào Redis; LLM lỗi, bấm Dừng hay API restart đều **Chạy tiếp** được từ bước đã xong, không tra cứu lại. Tool chỉ đọc nên chạy lại một bước là an toàn. Giới hạn: chưa lưu giữa bước; checkpoint giữ 1 giờ; lượt treo do restart chờ tối đa 1 phút; trang Tổng quan không hỗ trợ | AI-03 |
| K4 | Luồng bất đồng bộ và khả năng phục hồi? | ARQ + Redis: retry 3 lần, job timeout, cron dọn job treo; SSE cho hỏi đáp; ingest có trạng thái từng bước, lỗi thì `FAILED_PROCESSING` | QA-08 (cần bằng chứng test) |
| K5 | KV cache là gì, hệ thống có dùng không, tiết kiệm bao nhiêu? | Trong một lượt điều tra, context chỉ được nối thêm (có test) nên vLLM tái dùng được KV giữa các bước. Không nói intent gate và agent chung toàn bộ prefix. Mức tiết kiệm: dẫn số đo bật/tắt trên vLLM | AI-05 (chưa có số đo GPU) |
| K6 | Mỗi câu hỏi tốn bao nhiêu token, vì sao nhiều? | Cộng dồn qua các bước; chi tiết theo bước | AI-08 |
| K7 | Đánh giá tách tầng thế nào? | OCR: CER/WER; truy xuất: Hit@8, MRR, qrels; suy luận: J1–J8 + code metrics. Lỗi ở tầng nào thì sửa ở tầng đó | EVAL-07 (OCR chưa có) |
| K8 | Cách chấm điểm? LLM chấm LLM có đáng tin không? | Code metrics tất định trước; judge có rubric phiên bản, sanity test (negative control), cache; hiệu chỉnh với người bằng Kappa | EVAL-03 |
| K9 | Chi phí và thời gian toàn hệ thống? | Số liệu phiên GPU: chi phí mỗi câu, latency, throughput | OPS-01 |
| K10 | Prompt injection? Cả khi lệnh nằm trong tài liệu? | Hai lớp với câu hỏi người dùng; với tài liệu: phân định dữ liệu và chỉ dẫn; có câu golden kiểm | AI-01 (chưa có lớp cho tài liệu) |
| K11 | Chống bịa trích dẫn và bịa số thế nào? | Parser loại citation không tồn tại; bước verify số; tính toán qua tool | AI-02, AI-06 |
| K12 | Sao chọn pgvector, ARQ, SSE, monolith mô-đun? | Theo ADR | PTTK-04 |
| K13 | Chỉ vào một hàm bất kỳ: "giải thích đoạn này" | Hiểu từng dòng của luồng lõi | DEF-02 |
| K14 | Hybrid search làm gì? Chunking theo gì? | Vector + từ khóa; chunk theo trang, đoạn, bảng; có bounding box để highlight | Ôn `hybrid_search.py`, `chunker.py` |

### 8.2. Cô Ngọc — phân tích thiết kế, đảm bảo chất lượng phần mềm, báo cáo

| # | Câu hỏi | Hướng trả lời | Thực trạng / việc |
|---|---|---|---|
| N1 | Căn cứ nào để chọn bộ biểu đồ này? | Phương pháp hoặc trường phái + câu hỏi thiết kế mà mỗi biểu đồ trả lời | PTTK-01 |
| N2 | Sao vẽ X mà không vẽ Y? | Danh sách đã cân nhắc kèm lý do | PTTK-05 |
| N3 | Biểu đồ này vẽ ra để làm gì? Nó dẫn tới quyết định nào trong code? | Truy vết biểu đồ → module | PTTK-02 |
| N4 | Sơ đồ trạng thái có bước VERIFYING, code đâu? | Phải khớp | AI-02, PTTK-03 |
| N5 | Kế hoạch kiểm thử đâu? Chiến lược, cấp độ, tiêu chí dừng? | Test Plan | QA-01 |
| N6 | Độ phủ bao nhiêu? Sao phần X không test? | Số liệu `--cov` | QA-02 |
| N7 | Test frontend thế nào? | E2E Playwright | QA-04 |
| N8 | Có CI chưa? Hồi quy kiểm soát thế nào? | Workflow CI + eval hồi quy | QA-03 |
| N9 | Test phi chức năng (hiệu năng, bảo mật, chịu lỗi)? | Load test, test phân quyền, kịch bản lỗi | QA-05, QA-06, QA-08 |
| N10 | Golden set ai làm, ai duyệt? Có thiên lệch không? | Sinh bằng script, có gate tự động, người duyệt ký, có held-out | EVAL-04, EVAL-05 |
| N11 | Chỉ chạy 1 lần thì kết quả có ổn định không? | ≥ 3 lượt, Std, Pass^k, bootstrap CI | EVAL-02 |
| N12 | Đặc tả ghi p95 ≤ 3 s, đo được 20–89 s là sao? | Tách hai loại tác vụ; TTFT tiến trình ~72–78 ms đạt mục tiêu ≤ 2 s | DOC-05 |
| N13 | Con số trong chương X khác chương Y? | Không được xảy ra | DEF-04 |
| N14 | Yêu cầu này được kiểm chứng bởi test nào? | Ma trận truy vết | QA-09 |

### 8.3. Thầy Quảng — nghiệp vụ, thực tế, mở rộng

| # | Câu hỏi | Hướng trả lời | Thực trạng / việc |
|---|---|---|---|
| Q1 | Đã hỏi người dùng thật chưa? Họ nói gì? | Biên bản phỏng vấn | BIZ-01 (chưa có) |
| Q2 | Eval điểm cao, nhưng ai đảm bảo hệ thống giải quyết đúng vấn đề của người dùng? | Golden do / được chuyên viên duyệt; phỏng vấn; baseline thời gian của con người; feedback khi chạy thật | BIZ-01, EVAL-04, EVAL-06 |
| Q3 | Hệ thống trả lời được những dạng câu hỏi nào? Quy mô một câu hỏi nên ra sao? | Phân loại S1–S12 → A–E; phạm vi phủ; một câu một vấn đề xác minh; không viết tờ trình, không ra quyết định | BIZ-02 |
| Q4 | Bắn request vào CIC/T24 có giới hạn không? Tốn phí không? | Cache trước; hạn mức mỗi hồ sơ/ngày; giới hạn đồng thời; circuit breaker; mọi lần gọi kể cả lỗi đều vào nhật ký. Ở prod hệ thống không tự tra CIC, chuyên viên phải xác nhận | AI-04, AI-09 (đã làm) |
| Q5 | PII và masking? Dữ liệu có ra ngoài không? | Che ở log và Langfuse; LLM on-prem nên dữ liệu không rời hạ tầng; giải thích vì sao không che dữ liệu gửi LLM (giữ độ chính xác đối chiếu) | BIZ-03, D2 |
| Q6 | Chạy thật thì tốn bao nhiêu, chịu bao nhiêu người? | Sizing + chi phí từ số đo | OPS-01, OPS-02, QA-06 |
| Q7 | Tuân thủ tiêu chuẩn bảo mật nào? Ngân hàng có cài được không? | Bảng tuân thủ; container, offline, mô hình mở | OPS-03, OPS-04 |
| Q8 | AI sai, chuyên viên duyệt sai thì ai chịu? | Quản trị rủi ro mô hình; người quyết định; truy vết đầy đủ | BIZ-04 |
| Q9 | Làm sao hệ thống tốt lên theo thời gian? Feedback dùng thế nào? | Vòng cải tiến liên tục | OPS-05 |
| Q10 | Tích hợp hệ thống thật thế nào? | Adapter pattern, chỉ đọc; lộ trình pilot | OPS-06 |
| Q11 | Doanh nghiệp xin vay nộp tài liệu có cài lệnh lừa AI thì sao? | Lớp phòng thủ cho tài liệu + câu golden | AI-01 |
| Q12 | Đóng hồ sơ thì dữ liệu lưu bao lâu? Khách đòi xóa dữ liệu thì sao? | Chính sách lưu trữ; tách định danh khỏi log | BIZ-05 |
| Q13 | Dữ liệu CIC/T24 là giả thì kết quả có ý nghĩa gì? | Mô phỏng theo cấu trúc thật; tách đánh giá năng lực đối chiếu khỏi dữ liệu; hạn chế đã nêu | BIZ-07 |
| Q14 | Self-host trên cloud thì an toàn chưa? | Mục 2.1, **không** nói "ngoài nhà cung cấp không ai truy cập được" | D2 |
| Q15 | Hướng mở rộng? | Pilot, SSO, tích hợp thật, fine-tune embedding/reranker, đa doanh nghiệp, lọc quy định theo ngày thẩm định, chạy agent nền khi người dùng đóng trang | DEF-05 |

---

## 9. Bộ tài liệu đầu ra phải có trước ngày bảo vệ

- [ ] Báo cáo đồ án hoàn chỉnh, có chương **Hạn chế và hướng phát triển**
- [ ] Rationale thiết kế + ADR (DOC-01)
- [ ] Ma trận truy vết (PTTK-02 / QA-09)
- [ ] Kế hoạch và báo cáo kiểm thử, kèm độ phủ (DOC-02)
- [ ] Báo cáo eval cuối: 3 tầng, nhiều lượt, Kappa, held-out, ablation (DOC-03)
- [ ] Bảng tuân thủ, chi phí và sizing (DOC-04)
- [ ] Biên bản phỏng vấn người dùng (DOC-06)
- [ ] Phân loại câu hỏi thẩm định (DOC-07)
- [ ] Slide + video demo dự phòng
- [ ] Hệ thống đã deploy, có smoke test, có backup

---

## 10. Rủi ro của chính kế hoạch và phương án dự phòng

| Rủi ro | Dấu hiệu | Phương án |
|---|---|---|
| Không book được người dùng thật | Đến CN 06/12 chưa có lịch | Phỏng vấn online hoặc qua tin nhắn; tối thiểu gửi bảng 10 câu hỏi mục 5.1 cho 2–3 người làm ngân hàng; nêu rõ trong Hạn chế |
| Phiên GPU thất bại (không thuê được, OOM, mô hình chạy sai) | Smoke test lỗi | Chuẩn bị sẵn 2 nhà cung cấp; giảm context hoặc chọn GPU lớn hơn; tối thiểu vẫn phải có 1 lượt 52 câu + load test; tệ nhất thì giữ số liệu OpenRouter và ghi rõ trong Hạn chế |
| Sửa code ngày T2 làm hỏng app | Smoke test fail sau deploy | Đóng băng nghiêm ngặt; chỉ merge thay đổi có test; giữ tag bản chạy được gần nhất |
| Eval lại cho kết quả kém hơn | Điểm thấp hơn v2 | Không giấu: phân tích nguyên nhân (cấu hình, lượng tử hóa, prompt). Ngưỡng go/no-go đã chốt trước nên không bị nghi chỉnh số |
| Hết thời gian | Trễ mốc kiểm soát | Cắt theo thứ tự P2 → P1; mọi mục bị cắt chuyển vào "Hạn chế và hướng phát triển" kèm lý do |
| Sửa chéo module của nhau | `git diff` có file ngoài phạm vi | Tuân thủ `AGENTS.md`; kiểm tra `git status` trước mỗi commit |

---

## 11. Phụ lục: vị trí file tham chiếu

| Nội dung | File |
|---|---|
| Ghi chú gốc của nhóm | `ontap_baocao/thong-tin-tong-quan.md` |
| Bối cảnh thiết kế, use case, NFR | `docs/system_design_architecture_context.md` |
| Tài liệu PTTK | `docs/N6_phan_tich_thiet_ke.docx` |
| Khung nghiệp vụ S0–S12 | `docs/KHUNG_NGHIEP_VU_CREDIT_ANALYST_TU_ONBOARD_DEN_PROPOSAL.md` |
| Nghiên cứu hệ thống ngoài | `docs/external-system-research.md` |
| Schema CSDL | `backend/alembic/sql/0001_schema.sql`, `docs/schema.sql` |
| Agent loop, prompt, parser | `backend/app/modules/investigation/agent/` |
| Công cụ của agent | `backend/app/modules/investigation/tools/` |
| Intent gate và guardrail | `backend/app/modules/conversation/services/intent_gate_service.py` |
| LLM gateway | `backend/app/infrastructure/llm_gateway/client.py` |
| OCR, chunking, embedding | `backend/app/infrastructure/document_processing/` |
| Worker | `backend/app/workers/arq_worker.py`, `backend/app/workers/tasks/` |
| Cấu hình | `backend/app/core/config.py` |
| Che PII | `backend/app/core/pii_redactor.py` |
| Phân quyền | `backend/app/api/deps.py` |
| Adapter hệ thống ngoài | `backend/app/infrastructure/external/` |
| Triển khai | `deploy/docker-compose.yml`, `deploy/nginx/nginx.conf`, `Makefile` |
| Khung eval | `evals/README.md` |
| Golden set và changelog | `evals/golden/` |
| Báo cáo so sánh mô hình v2 | `evals/problem/eval_report_v2_qwen3_vs_gemma4.md` |
| Sổ đăng ký các lượt chạy | `evals/reports/runs_registry.csv` |
| Phân tích OCR | `note-local/note/ocr/ocr-pipeline-deep-dive-and-bottlenecks.md` |
| Task theo tuần của nhóm | `tasks/team/w6` … `tasks/team/w10` |
