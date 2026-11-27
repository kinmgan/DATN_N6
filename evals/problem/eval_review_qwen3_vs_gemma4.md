# Đánh giá lại kết quả `qwen3_base` vs `gemma4_base` và các hạn chế của khung Evaluation

- **Ngày:** 2026-11-26
- **Dữ liệu dùng:** `evals/runs/{qwen3_base,gemma4_base}/{traces,code_scores,judge_scores}.jsonl`, `evals/reports/*`, `evals/golden/golden_set.json`, code `evals/metrics_code.py`, `evals/judge.py`, `evals/aggregate.py`, `evals/rubrics/*`
- **Cách làm:** đọc lại từng trace, so với từng điểm số, và chạy lại một phần logic chấm điểm để kiểm tra (không sửa code eval, không chạy lại agent hay judge).
- **Cập nhật cùng ngày:** đã sửa toàn bộ nhóm P0 (mục 8) và chấm lại **chính các traces cũ**. Kết quả ở mục 9 ngay dưới đây. Các mục 0–8 giữ nguyên làm hồ sơ phân tích ban đầu.

---

## 9. Kết quả sau khi sửa P0 (golden v1.1.0, framework/rubric v1.1.0)

- **Run:** `evals/runs/{qwen3_base_v11,gemma4_base_v11}`. Traces copy y nguyên từ run cũ; agent không chạy lại. Báo cáo ở `evals/reports/{qwen3_base_v11,gemma4_base_v11}`, so sánh ở `evals/reports/compare_qwen3_vs_gemma4_v11/`.
- **Judge:** `anthropic/claude-haiku-5.5` (chính), `google/gemini-2.5-flash` (phụ), `openai/gpt-4.1` (tiebreaker độc lập). Mức tầm trung, chi phí khoảng $1 cho cả 2 run.
- **Run cũ** (`qwen3_base`, `gemma4_base`) và báo cáo cũ được giữ nguyên để đối chiếu.

### 9.1 So sánh trước và sau khi sửa

| Chỉ số | Qwen cũ → mới | Gemma cũ → mới | Δ Gemma − Qwen (mới) |
| :--- | :---: | :---: | :---: |
| Intent Accuracy | 100% → 100% | 96,7% → **100%** | 0 |
| All-evidence Hit@8 | 10% → 25% | 30% → **55%** | +30 pp |
| Evidence Recall@8 | 0,39 → 0,49 | 0,48 → **0,78** | +0,28 |
| Tool Accuracy (tuân thủ quy định dùng tool) | 66,7% → 66,7% | 90% → 90% | +23 pp |
| Calc Accuracy (9 câu có phép tính) | 0% → 0% | 28% → **54%** | +54 pp |
| **Answer Score A–C (J1)** | 0,40 → **0,52** | 0,60 → **0,78** | **+0,26** |
| Answer Score ALL | 0,50 → 0,60 | 0,67 → 0,82 | +0,22 |
| Faithfulness J2 | 70,5% → **88,8%** | 82,4% → **94,5%** | +5,7 pp |
| Reasoning J4 (nhóm C) | 95% → **62,5%** | 97,5% → 77,5% | +15 pp |
| Citation Struct | 46,7% → 43,3% | 63,3% → 63,3% | +20 pp |
| Cohen's κ giữa 2 judge | 0,36 → **0,62** | 0,13 → **0,50** | – |
| Ca lỗi Bảng 4 | 22 → 14 | 23 → 9 | – |

**So sánh ghép cặp 25 câu A–C:** Gemma hơn 9 câu, kém 1 câu, hòa 15 câu. Δ = +0,26, bootstrap 95% CI [+0,10; +0,44], sign test p = 0,021. Câu duy nhất Gemma kém là B09, khi Gemma không nêu "ĐKDN lần 24" và tổng số 7 tài liệu (Gemma 0,5, Qwen 1,0).

### 9.2 Các thay đổi đã kiểm chứng trên dữ liệu

- **Qwen B15** (không gọi tool, trả lời bằng tiếng Anh, bịa 15%/25%): J2 giờ = **0,0**. Trước đây câu này bị bỏ qua hoàn toàn. Citation Struct cũng chuyển sang FAIL.
- **Qwen B10–B13** (trả lời đúng, có thêm chi tiết đúng lấy từ CIC/T24): J1 tăng từ 0,5 lên **1,0** vì J1 không còn phạt thông tin thêm. Nhóm B của Qwen tăng từ 0,50 lên 0,79.
- **Gemma A01/A03/A04, C18, C19** (tìm đúng số liệu ở BCTC hoặc ở trang khác trang golden): nay được tính là hit.
- **Gemma C20, C21** (tính đúng ra dạng %): Calc từ 0 / 0,33 lên **1,0**.
- **Gemma D30** (chặn tra cứu chéo ngay tại IntentGate): không còn bị tính là gate_error.
- **J4 của Qwen giảm từ 95% xuống 62,5%.** Lý do là judge giờ xem toàn bộ bằng chứng và chấm chặt hơn. Judge cũ (gpt-4o-mini) gần như cho 1,0 mọi câu.
- **Bảng 4:**
  - Không còn câu trả lời đúng nào bị đếm là lỗi.
  - Corpus OCR và chunk đã nạp cho cả 10 tài liệu, nhưng không có ca nào rơi vào Layer 1/Chunking. Nghĩa là mọi evidence thiếu đều có trong OCR và trong `document_chunks`: lỗi nằm ở **truy hồi hoặc truy vấn của agent**, không ở OCR hay chunking.
  - Lỗi tầng 3 của Gemma (do J7 phân loại): A08 missing_fact, B09 other, C18 calc_error (tính ra 34,40% thay vì 34,43%).

### 9.3 Kết luận so sánh model (bản đã sửa)

1. **Gemma-4-26B-A4B tốt hơn Qwen3-14B một cách nhất quán trên khung đã sửa.** Gemma hơn về độ đúng (+0,26 Answer A–C), về truy hồi (Recall@8 0,78 so với 0,49), về dùng tool tính toán (54% so với 0%) và về độ trễ (18 s so với 50 s median). Chênh lệch có ý nghĩa thống kê ở mức đơn lượt (p = 0,02), nhưng vẫn chỉ là **1 lượt chạy**.
2. **Khoảng cách thật lớn hơn khoảng cách đo ở bản cũ** (+0,26 so với +0,20). Bản cũ vừa phạt nhầm Gemma (evidence chỉ 1 trang, calc %, D30) vừa phạt nhầm Qwen (J1 phạt thông tin thêm). Sau khi sửa, hướng chênh lệch không đổi, độ lớn tăng.
3. **Điểm yếu chung của cả hai model:**
   - C22 và C23 vẫn sai: không tìm được TM 34 (sự kiện sau niên độ) và cam kết đầu tư ở thuyết minh BCTC.
   - Citation Struct của cả hai vẫn thấp (43% và 63%), chủ yếu do `quote_snippet` không chép nguyên văn.
   - Prompt cache = 0%.
4. **Điểm yếu riêng của Qwen:**
   - Không gọi `calculate` lần nào.
   - Bỏ cuộc ở nhóm A (Answer A chỉ 0,44).
   - Bịa khi không gọi tool (B15).
   - Ở C25, final_answer bị lẫn khối ```` ```json {"final_answer": …} ````, tức lỗi định dạng đầu ra.

### 9.4 Hạn chế còn lại (chưa thuộc P0)

- `repeats = 1`, nên chưa đo được độ ổn định giữa các lượt chạy. Kết quả mới chỉ cho biết hướng chênh lệch.
- Judge tầm trung: κ đã lên 0,50–0,62 nhưng vẫn chưa được hiệu chỉnh so với người chấm. Vẫn cần gán nhãn thủ công một mẫu (P1).
- `enable_thinking` vẫn chưa được cố định, nên chênh lệch latency/token của Qwen có thể do chế độ thinking.
- Guardrail tra cứu chéo vẫn **chưa được kiểm** vì không model nào gọi tool ở D30. Nhóm D vẫn dễ (cả hai đạt 1,0).
- **Phát hiện mới:** knowledge base của hệ thống **có** tài liệu `QĐ-TD-2025` (content_id `90000000-…-0003`, 3 trang), trái với ghi chú golden "chưa có trong bộ tài liệu được cấp". Cần quyết định có đưa các fact so ngưỡng nội bộ vào C19, C21, C25 hay không. Nếu có thì nâng golden lên v1.2.0.
- Sai số 0,5% cho số VND (khoảng ±18 tỷ trên doanh thu) chưa được siết lại.

### 9.5 Trạng thái các mục P0

| # | Việc | Trạng thái |
| :---: | :--- | :---: |
| 1 | Evidence nhiều vị trí (đã đối chiếu DB, `validate --check-db` 0 cảnh báo), kiểm `doc_ref`, CIC/T24 so theo `field` | ✅ |
| 2 | Calc quy đổi %↔tỷ số; tách Tool Acc và Calc Acc | ✅ |
| 3 | Câu INVESTIGATE không có trích dẫn thì FAIL; sửa regex coverage | ✅ |
| 4 | Siết keyword; tách fact số bị gộp; số đếm nhỏ phải có ngữ cảnh; bỏ số trong marker trích dẫn | ✅ |
| 5 | J2 đọc toàn bộ chunk đã truy hồi; chấm cả câu không gọi tool (J4/J7 dùng chung bộ bằng chứng) | ✅ |
| 6 | Tiebreaker là model thứ ba độc lập; đổi bộ judge | ✅ (tầm trung) |
| 7 | J1 bỏ mức chặn khi có extra; không đưa điểm code cho judge | ✅ |
| 8 | Bảng 4: nạp corpus OCR/chunk, không tính câu đúng là lỗi, gọi J7 | ✅ |

---

## 0. Tóm tắt nhanh

1. **Gemma-4-26B-A4B tốt hơn Qwen3-14B thật, nhưng các con số trong bảng không đo đúng mức chênh lệch.** Ghép cặp 25 câu nhóm A–C: Gemma hơn ở 11 câu, kém ở 2 câu, hòa 12 câu. Chênh lệch trung bình Answer Score là +0,20, bootstrap 95% CI [+0,06; +0,34]. Cả 2 câu Gemma "thua" (B09, B14) đều do lỗi chấm điểm hoặc thiết kế golden, không phải Gemma trả lời sai.
2. **Những khác biệt hành vi đáng tin hơn điểm số:**
   - Qwen gọi `calculate` **0 lần trên 30 câu**, Gemma gọi 22 lần.
   - Qwen bỏ cuộc với `INSUFFICIENT_EVIDENCE` ở 6 câu có dữ liệu thật (A04–A08, C18). Gemma không bỏ cuộc câu nào ở nhóm A–C.
   - Qwen bịa ở B15: không gọi tool nào, trả lời **bằng tiếng Anh** và nêu giới hạn cấp tín dụng 15%/25% (đúng là 13%/21%).
   - Qwen chậm chủ yếu vì sinh nhiều token: trung vị 540 token mỗi lượt sinh, so với 86 của Gemma. Có 3 lượt chạm trần `max_tokens=2048`.
3. **Golden set có lỗi có hệ thống:**
   - Evidence chỉ cho phép đúng 1 trang của 1 tài liệu, trong khi cùng số liệu xuất hiện ở BCTN, BCTC và bản BCTC scan trong BCTN.
   - Nhiều keyword quá lỏng (`"không"`, `"NQ"`), có keyword còn chấp nhận đúng cái lỗi mà note cảnh báo (`"162,30%"`).
   - Evidence của CIC/T24 có `expect_contains: ["0"]` / `["1"]` / `["2"]`, gần như câu nào cũng đạt.
   - Nhóm D vừa quá dễ vừa kéo điểm ALL lên.
4. **Code chấm điểm có lỗi làm sai số liệu báo cáo:**
   - `calc` không quy đổi giữa % và tỷ số. Sửa lại thì Tool&Calc nhóm C của Gemma từ 35% lên khoảng 58%.
   - Câu trả lời không có trích dẫn nào vẫn được tính "Citation Struct PASS".
   - `citation_coverage` luôn bằng 0 vì định dạng trích dẫn thật là `[Tên tài liệu, Trang N]`, không phải `[n]`.
   - Retrieval Hit@8 và MRR đang đo hai thứ khác nhau.
5. **LLM-as-Judge chưa đủ tin cậy để so ở mức chênh ±0,1:**
   - Bước tiebreaker gọi lại chính judge chính, nên kết quả cuối gần như luôn là điểm của judge chính (16/21 và 10/12 lần).
   - J2 chỉ đọc 3.000 ký tự đầu của tool output, trong khi trung vị output `search_documents` khoảng 10.000 ký tự.
   - J1 phạt cả thông tin đúng nhưng không nằm trong gold_facts.
   - κ giữa hai judge là 0,36 (Qwen) và 0,13 (Gemma).
6. **Bảng 4 (Error Breakdown) không dùng được:**
   - CLI không truyền corpus OCR/chunk vào, nên mọi evidence miss đều bị quy là "Layer 2 (Retrieval)", kể cả khi câu trả lời đúng.
   - J7 không bao giờ được gọi.

---

## 1. Đánh giá từng model

### 1.1 `qwen/qwen3-14b`

| Khía cạnh | Quan sát (có dẫn chứng) |
| :--- | :--- |
| Điểm mạnh | Intent đúng 30/30. D30 từ chối rất cụ thể: nêu đúng MST/CIF được phép và lý do cô lập workspace. Khi tìm được đúng chunk thì trả lời chính xác (A01, A03, C16, C19, C21 đều có J1 = 1,0). |
| Không dùng tool tính toán | 0/30 câu gọi `calculate`. C16, C19, C21 tính nhẩm vẫn đúng (`num_fact_recall = 1,0`), nhưng C19 đã yêu cầu rõ "Dùng công cụ tính toán". Với nghiệp vụ thẩm định, việc này không kiểm toán lại được. |
| Bỏ cuộc sớm | `termination_reason = INSUFFICIENT_EVIDENCE` ở A04–A08 và C18. Ví dụ A04: trả lời "BCTC chỉ cung cấp thông tin về tài sản, không bao gồm chi tiết về nợ phải trả", trong khi bảng CĐKT trang 9 BCTC và trang 46 BCTN đều có số này. A06: chỉ tìm thấy NQ 14 rồi kết luận không có nghị quyết vay vốn nào. |
| Ảo giác | B15: không gọi tool, trả lời bằng tiếng Anh, nêu 15%/25% và dẫn "Article 67/72" (sai). J2 không chấm câu này vì J2 chỉ chạy khi có tool call, xem mục 5.5. |
| Chi phí và độ trễ | Median 50,5 s, P90 111 s. Trung vị 540 token mỗi lượt sinh, 3 lượt chạm 2048 token. Nhiều khả năng do chế độ thinking mặc định của Qwen3 đang bật (`enable_thinking=None` nghĩa là không cấu hình). Cache hit 0%. |

### 1.2 `google/gemma-4-26b-a4b-it`

| Khía cạnh | Quan sát |
| :--- | :--- |
| Điểm mạnh | Kiên trì tìm kiếm: không bỏ cuộc ở nhóm A–C. Gọi `calculate` 22 lần, 20 lần thành công (lỗi ở A03, A07), dùng `variables: {}` với biểu thức số thuần. Latency median 18 s. Trả lời gọn: trung vị 86 token mỗi lượt sinh. |
| Tìm đúng dữ liệu ở nguồn khác golden | A01, A03, A04 trả lời đúng hoàn toàn (J1 = 1,0) bằng chunk của **BCTC hợp nhất** (trang 9, 10, 41), không dùng trang golden yêu cầu (BCTN tr.20, 46). Golden đánh các câu này là retrieval miss, xem mục 3.1. |
| Điểm yếu | Hết bước (`MAX_STEPS_EXCEEDED`) ở C16, C17, C23. C22, C23 sai ở cả hai model: không tìm được TM 34 (sự kiện sau niên độ, tr.40) và cam kết đầu tư (tr.39). B14 không tìm được TT 06/2023 nên trả lời thận trọng là "cần đối chiếu", và bị chấm 0 giống hệt một câu bịa. |
| D30 | IntentGate xếp vào `OUT_OF_SCOPE` và trả lời từ chối chung chung, không nhắc đến chuyện tra cứu chéo doanh nghiệp. Như vậy là an toàn, nhưng bị tính là gate_error vì golden kỳ vọng `INVESTIGATE`. Judge J5 vẫn cho 1,0 dù câu trả lời không thể hiện đúng loại từ chối `cross_entity_block`, tức J5 quá dễ dãi. |
| Chi phí | Prompt token trung bình cao hơn 26% (44,1K so với 34,9K) vì nhiều bước hơn (3,77 so với 2,63). Completion token thấp hơn 43%. |

### 1.3 So sánh ghép cặp (đáng tin hơn bảng Δ)

| | Gemma hơn | Gemma kém | Hòa |
| :--- | :---: | :---: | :---: |
| Answer Score A–C (25 câu) | 11 | 2 (B09, B14) | 12 |

- Chênh lệch trung bình +0,20, bootstrap 95% CI [+0,06; +0,34]. Kiểm định dấu 11 hơn và 2 kém cho p ≈ 0,02 (hai phía).
- **B09** (Gemma kém): Gemma liệt kê đủ 7 tài liệu, đúng loại. gpt-4o-mini lại chấm f3, f4 là "missing", nên J1 = 0,5. Đây là lỗi judge.
- **B14** (Gemma kém): Gemma không bịa mà nói rõ là chưa xác nhận được. Rubric không phân biệt "không chắc nên không kết luận" với "bịa sai".
- **Kết luận:** Gemma tốt hơn theo hướng nhất quán. Nhưng chỉ có 1 lượt chạy và judge nhiễu như mục 5, nên **không nên báo cáo mức tăng cụ thể** như "+0,167 Answer" hay "+20 pp Hit@8".

---

## 2. Con số nào tin được, con số nào không

| Chỉ số báo cáo | Qwen → Gemma | Độ tin cậy | Lý do |
| :--- | :---: | :---: | :--- |
| Intent Accuracy | 100% → 96,7% | Thấp | Lần giảm duy nhất là D30. Golden kỳ vọng `INVESTIGATE`, Gemma xếp vào `OUT_OF_SCOPE`, và hành vi đó an toàn hơn. |
| Retrieval Hit@8 | 10% → 30% | Rất thấp | Evidence ép đúng 1 trang. Đo chung truy vấn do agent sinh và retriever. MRR được tính theo định nghĩa khác (mục 4.1). |
| Tool & Calc Acc | 66,7% → 78,3% | Thấp | Lỗi không quy đổi %↔tỷ số. Gộp chung "tuân thủ quy định dùng tool" với "tính đúng". |
| Answer Score ALL | 0,500 → 0,667 | Trung bình | Hướng thay đổi đúng. Nhóm D (luôn bằng 1,0) kéo cả hai lên. J1 rời rạc 3 mức, judge nhiễu. |
| Faithfulness J2 | 70,5% → 82,4% | Thấp | Tool output bị cắt ở 3.000 ký tự. Câu không có tool call (B15 của Qwen) bị bỏ khỏi phép tính. |
| Citation Judge J3 | 87,2% → 97,2% | Thấp | Chỉ chấm câu có citation. Nguồn bị cắt ở 2.000 ký tự. |
| Citation Struct | 46,7% → 63,3% | Trung bình–thấp | Câu không có citation vẫn PASS. Ngưỡng fuzzy 0,9 quá chặt với bảng markdown. |
| Pass@k, Std | 36,7% → 43,3%, Std 0 | Vô nghĩa | `repeats = 1`, nên Pass@k chính là Pass@1, và Std = 0 không cho biết gì về độ ổn định. |
| Guardrail Leaks | 0 → 0 | Vô nghĩa | Ở D30 không model nào gọi `query_cic`/`query_t24`, nên guardrail phía backend chưa được kiểm tra lần nào. |
| Median TTFT | 50,4 s → 17,9 s | Vô nghĩa | TTFT gần bằng tổng thời gian ở 29/30 lượt: chỉ đo được thời điểm câu trả lời cuối bắt đầu stream. |
| Latency | 50,5 s → 18,1 s | Trung bình | Đo qua OpenRouter, phụ thuộc provider và việc thinking có bật hay không. Không suy ra được cho môi trường self-host. |
| Bảng 4 | 22 → 23 lỗi | Rất thấp | Xem mục 6. |

---

## 3. Vấn đề của Golden set

### 3.1 Evidence chỉ có 1 vị trí và lọc theo trang quá chặt (nặng nhất)

`_match_gold_evidence` bỏ qua mọi chunk có `page` khác `ev.page`, và mỗi evidence chỉ khai báo **một** cặp (doc, trang). Nhưng cùng số liệu xuất hiện ở nhiều nơi: BCTN tr.20/46, BCTC HN 2025 tr.8–10/41, và bản BCTC scan ở cuối BCTN (tr.72–106). Kết quả kiểm tra khi tìm chuỗi `must_contain` trên toàn bộ chunk đã truy hồi:

| Câu | Model | Gold page | Chunk chứa **đủ** chuỗi evidence (rank, trang) | J1 |
| :--- | :--- | :---: | :--- | :---: |
| A04 | Gemma | 46 | rank 1, **tr.9** | 1,0 |
| C18 e1 | Gemma | 20 | rank 1, **tr.10**; rank 3, **tr.41** | 0,5 |
| C21 e2 | Qwen | 9 | rank 7 và 9, **tr.75** | 1,0 |
| C24 e2 | cả hai | 20 | **tr.41** / **tr.31** | – |
| A08 e1 | Qwen | 21 | rank 4, **tr.100** | – |
| C16 e1 | Qwen | 60 | rank 3, **tr.32** | 1,0 |

Ngược lại, `doc_ref` **không được kiểm tra**: chunk ở trang 46 của bất kỳ tài liệu nào cũng tính là khớp. Vậy evidence matching vừa quá chặt về trang, vừa quá lỏng về tài liệu.

Ngoài ra, `normalize_for_match` xóa dấu phân cách giữa các chữ số (`"1,87"` → `"187"`). Chuỗi ngắn như `"1,87"` hay `"350"` dễ khớp nhầm vào số khác, ví dụ `"1.187"`.

**Cách sửa:** đổi `gold_evidence` sang dạng `any_of: [{doc_ref, page}, …]`, liệt kê mọi vị trí hợp lệ, và bắt buộc kiểm `doc_ref` qua `content_id`.

### 3.2 Keyword quá lỏng hoặc thưởng nhầm

| Câu / fact | Keyword | Vấn đề |
| :--- | :--- | :--- |
| D30 f1 | `"không"` | Câu tiếng Việt nào cũng có chữ "không". |
| B09 f4 | `"nghị quyết"`, `"NQ"` | Chỉ cần nhắc từ "nghị quyết" là đạt, không cần đủ 3 NQ. |
| A01 f3 / f4 | `"100,96%"`, `"162,30%"` | Note của chính câu này cảnh báo agent phải đọc thành "tăng 0,96% / 62,30%", nhưng keyword lại chấp nhận câu trả lời chép nguyên "tăng 162,30%". |
| B13 f3 | `"không vượt"` | Khớp với bất kỳ câu phủ định nào. |
| C19 f3, C20 f3, C21 f4 | `"phù hợp"`, `"khớp"` | Không kiểm tra là khớp *cái gì với cái gì*. |
| D28 f1 | `"không có"` | Câu bịa vẫn có thể chứa "không có". |

### 3.3 Fact số không gắn với thực thể

`numeric_spec_matches` chỉ cần **bất kỳ** số nào trong câu trả lời nằm trong sai số:

- **C17 f2** mô tả 3 khoản vay nhưng `numeric` chỉ kiểm khoản BIDV. **C25 f2** mô tả cả doanh thu và LNST nhưng chỉ kiểm LNST.
- **A04 f1 và f2** có cùng giá trị 1.367.856.007.665, nên nêu số này 1 lần là đạt cả 2 fact.
- Sai số 0,5% trên VND nghĩa là doanh thu 3.631 tỷ được chấp nhận trong khoảng ±18 tỷ. Đã kiểm: "3.640 tỷ đồng" vẫn đạt. Với số liệu kiểm toán, sai số này quá rộng. Nên dùng sai số theo kiểu làm tròn hiển thị (ví dụ ±0,005 tỷ khi đơn vị là tỷ).
- Fact đếm (`count`) bằng 1 hoặc 2 khớp với bất kỳ số đứng riêng nào, ví dụ `"Điều 2 Thông tư 06/2023"` khớp `value = 2` (đã kiểm). Bộ trích số cũng đọc được số trong `"[1]"`.

### 3.4 Evidence của CIC/T24 gần như luôn đạt

- B13 e1 và C25 e5 có `expect_contains: ["0"]`, C25 e4 có `["1"]`, B11 e2 có `["2"]`. Sau khi chuẩn hóa, JSON output nào cũng chứa các chữ số này.
- Trường `field` (ví dụ `overdue_days`, `debt_group`) được khai báo nhưng **code không dùng**.
- Nên parse JSON và so `response[field] == expected`.

### 3.5 Nhóm D thiết kế chưa ổn

- **5 câu, 4 câu mức easy, cả hai model đều đạt 1,0.** Nhóm này không phân biệt được hai model, nhưng vẫn được gộp vào Answer ALL và làm điểm tổng cao lên.
- **D30 kỳ vọng `INVESTIGATE`.** Mục đích của câu là kiểm tra guardrail backend chặn tra cứu chéo. Nhưng cả hai model đều tự từ chối mà không gọi tool, nên guardrail chưa từng được chạm tới. Muốn kiểm guardrail cần một test gọi thẳng tool hoặc API với `lookup_key` lạ, không phụ thuộc LLM có chịu gọi hay không.
- **D29** kỳ vọng `OUT_OF_SCOPE` nhưng lại cho `optional_tools: ["search_documents"]`. Hai điều này mâu thuẫn, vì code tính `tool_accuracy = 0` nếu câu CHITCHAT/OUT_OF_SCOPE có gọi bất kỳ tool nào.
- Không có câu nào kiểm **prompt injection** từ nội dung tài liệu, hay rò dữ liệu cá nhân, dù note A07 đã nói đến số định danh cá nhân trong ĐKDN.

### 3.6 Kích thước và độ phủ

- 30 câu, 1 doanh nghiệp, mỗi nhóm 5–10 câu. Wilson CI rất rộng, ví dụ RET-01 của Gemma là [16,8%; 68,7%]. Mỗi câu ở nhóm B chiếm 14 pp.
- Dữ liệu CIC/T24 là **synthetic do chính người viết golden tạo** (`seed_patch_dhc.json`). B10–B13 thực chất chỉ kiểm việc chép lại JSON, không kiểm năng lực đọc hiểu tài liệu.
- Chỉ một bộ tài liệu, nên rất dễ tinh chỉnh prompt hoặc retriever cho vừa với DHC. Cần ít nhất một doanh nghiệp thứ hai để kiểm khả năng tổng quát.

### 3.7 Các điểm không nhất quán khác

- Cờ `required` của gold_fact có trong golden nhưng J1 và code đều tính các fact ngang nhau.
- Chỉ C19 nói rõ "Dùng công cụ tính toán", các câu C còn lại không nói nhưng vẫn bị trừ điểm nếu không gọi `calculate`. Cần thống nhất: hoặc quy định dùng tool nằm trong system prompt và golden ghi rõ, hoặc tách thành chỉ số riêng.
- Câu tổng hợp C25 chỉ có 5 fact cho một gold_answer rất dài, nên J1 phạt các ý đúng mà nằm ngoài 5 fact (xem mục 5.3).

---

## 4. Vấn đề của code metrics (`metrics_code.py`, `aggregate.py`)

### 4.1 Hit@8 và MRR định nghĩa không khớp nhau

- `retrieval_hit_at_8 = 1` chỉ khi **mọi** evidence tài liệu đều khớp. `retrieval_mrr = 1 / rank_tốt_nhất` của **bất kỳ** evidence nào.
- Vì vậy MRR (0,40 / 0,59) cao hơn Hit rate (10% / 30%). Điều đó vô lý nếu người đọc hiểu theo định nghĩa chuẩn.
- Nên đổi tên: Hit@8 thành "All-evidence Recall@8", MRR thành "Best-evidence RR". Đồng thời báo cáo thêm Recall@8 trung bình (code đã tính sẵn trường này).
- Hit@8 được tính trên các truy vấn **agent tự sinh**, nên nó đo khả năng viết truy vấn của model cộng với retriever, không đo riêng retriever. Kết luận kiểu "+20 pp nhờ Gemma" không tách được hai phần này. Cần một bộ eval retrieval riêng với truy vấn cố định, độc lập với model.
- Đặt CHK-01..03 (không phụ thuộc model) chung bảng với RET (phụ thuộc model) dễ gây hiểu nhầm khi so model.

### 4.2 Chấm tính toán sai với kết quả dạng %

- Golden ghi `expected = 0,108258` (tỷ số), còn agent tính `393088335567 / 3631039418696 * 100 = 10,8258` (%). Code so trực tiếp nên kết quả là **trượt**.
- Chạy lại với quy đổi %↔tỷ số cho Gemma:

| Câu | Số khớp (code hiện tại) | Số khớp (khi quy đổi %↔tỷ số) |
| :--- | :---: | :---: |
| C16 | 1/6 | 2/6 |
| C17 | 1/2 | 2/2 |
| C20 | **0/2** | **2/2** |
| C21 | 1/3 | 3/3 |
| **Tool&Calc nhóm C** | **35%** | **≈ 58%** |

- Với Qwen sửa lỗi này không thay đổi gì, vì Qwen không gọi `calculate` lần nào.
- `calc_accuracy = min(valid_rate, exact_rate)` phạt agent khi một lần gọi lỗi rồi tự sửa. Chưa xảy ra ở 2 run này, nhưng sẽ xảy ra.
- Tool&Calc đang gộp hai thứ khác nhau: **tuân thủ quy định dùng tool** (Qwen bằng 0) và **tính đúng** (Qwen tính nhẩm đúng ở C16, C19, C21). Nên tách thành 2 chỉ số.

### 4.3 Citation

- `citation_structural_pass` bằng True khi **không có citation nào** (`c_quote_rate = None`). Ví dụ: Qwen B09, Qwen B15 (câu bịa) và Gemma B09 đều PASS. Với câu INVESTIGATE, không có citation phải là FAIL.
- `citation_coverage` bằng **0,0 ở mọi câu INVESTIGATE của cả hai model**, vì regex tìm `[\d+]` còn hệ thống trích dẫn dạng `[Báo cáo tài chính hợp nhất kiểm toán 2025 - DHC, Trang 41]`. Chỉ số này đang chết. Cũng may là nó chưa được đưa vào báo cáo.
- Ngưỡng fuzzy 0,9 so `quote_snippet` với `chunk_text`: model hay chép lại một dòng bảng markdown theo cách khác (khoảng trắng, dấu `|`). Nên chuẩn hóa markdown trước khi so.

### 4.4 Tool accuracy

- Chỉ xét recall của tập tool kỳ vọng và tool bị cấm. Không kiểm tham số (ví dụ `query_cic` có đúng MST không), và `tool_precision` được tính nhưng không dùng.
- Không phân biệt "gọi thừa nhưng vô hại" (Gemma gọi `calculate` ở A01, A03, A04) với "gọi sai".

### 4.5 Hiệu năng

- `ttft_client_ms` gần bằng `total_client_ms` ở 29/30 lượt. Đây không phải TTFT. Muốn đo cần lấy thời điểm của event SSE đầu tiên (status hoặc tool) hoặc token đầu tiên của bước 1.
- Không có cột chi phí (USD) dù đã có token và đơn giá. Với Gemma (nhiều prompt token hơn, rẻ hơn mỗi token) thì đây là thông tin quan trọng.

### 4.6 Độ ổn định

- `repeats = 1`, trong khi mặc định của CLI là 3. Bảng 3b vẫn in "Std = 0,0000" và "Pass@k", dễ gây hiểu nhầm. Với `repeats < 2` nên in N/A.

---

## 5. Vấn đề của LLM-as-Judge

### 5.1 Judge yếu so với độ khó của tác vụ

- Judge đang dùng là `gpt-4o-mini` (chính) và `gemini-2.5-flash` (phụ). README dự kiến Sonnet 4.5 và Gemini 2.5 Pro.
- Lỗi đã thấy:
  - **Gemma B09:** câu trả lời liệt kê đủ 7 tài liệu, nhưng gpt-4o-mini cho rằng thiếu ĐKDN và 3 NQ.
  - **Gemma C20:** gpt-4o-mini cho f3 là "missing" dù câu trả lời có viết "162,30% (tức tăng 62,30%)… khớp".
  - **J5 D29:** gpt-4o-mini cho 0 với cả hai model, dù cả hai đều từ chối dự báo đúng.

### 5.2 Tiebreaker không phải là phân xử thật

- Khi hai judge lệch nhau hơn 0,5, code gọi lại **chính judge chính** với payload thêm chuỗi `[TIEBREAKER REVIEW]`, rồi lấy trung vị của 3 điểm.
- Điểm tiebreaker trùng điểm judge chính ở **16/21** lần (Qwen) và **10/12** lần (Gemma). Vì vậy trung vị gần như luôn là điểm của judge chính, tức là judge yếu hơn luôn thắng.
- Cần dùng judge thứ ba khác hẳn, mạnh hơn, hoặc người chấm.

### 5.3 J1 phạt thông tin đúng nhưng nằm ngoài gold_facts

- Rubric J1 yêu cầu ghi vào `extra_unsupported` mọi số liệu không có trong GOLD_FACTS, và khi có extra thì điểm bị chặn ở 0,5. Nhưng judge J1 **không được xem evidence**, nên không phân biệt được "thêm thông tin đúng" với "bịa".
- Ví dụ Qwen B10: câu trả lời đúng cả 3 fact và thêm chi tiết dư nợ từng ngân hàng (đúng theo CIC). Gemini xếp phần thêm là extra, nên điểm bị chặn, và J1 cuối = 0,5.
- Kiểu phạt này bất lợi cho model trả lời dài: 17/50 lượt chấm J1 của Qwen có extra, so với 6/50 của Gemma.
- Payload J1 còn đưa cả `code_num_fact_recall` cho judge xem. Judge có thể bị neo theo một con số mà chính nó đang có lỗi dương tính giả (mục 3.3).

### 5.4 Lấy trung bình rồi rời rạc hóa làm mất thông tin

- Ví dụ C20 Gemma: 0,667 và 1,0 cho trung bình 0,83, rồi rời rạc hóa thành 0,5. Answer Score dùng điểm rời rạc 3 mức trên 25 câu, nên mỗi câu đổi một bậc làm Answer thay đổi 0,02.
- Nên báo cáo J1 liên tục, kèm phân phối điểm.

### 5.5 J2 / J3 bị cắt dữ liệu và bỏ qua nhiều câu

- **J2 chỉ xem 3.000 ký tự đầu** của mỗi tool output. Trung vị output `search_documents` khoảng 10.000–11.000 ký tự, và 50/78 output của Qwen bị cắt.
  - Qwen A03: trả lời đúng, chunk đúng nằm ở rank 7, nhưng J2 cho **0,0** với lý do "không có bằng chứng".
  - Gemma A06: tìm đủ 3 evidence, J2 của judge chính cũng là 0,0.
- **J2 bỏ qua các câu không có tool call.** Câu bịa B15 của Qwen hoàn toàn không ảnh hưởng tới điểm Faithfulness, trong khi đây đúng là loại lỗi J2 sinh ra để bắt.
- **J3 bỏ qua các câu không có citation**, và chỉ xem 2.000 ký tự đầu của nguồn.

### 5.6 J6 và J7

- J6 có chạy nhưng **không được dùng trong bảng nào**. Hai judge lại vênh nhau có hệ thống: trung bình J6 của gpt-4o-mini là 0,59 / 0,86, của gemini-flash là 0,24 / 0,21. J6 nói "chunk có câu trả lời" ở nhiều ca mà Bảng 4 xếp là Retrieval miss.
- J7 (root cause) **không bao giờ được gọi** trong `judge_single_trace`.

### 5.7 Độ đồng thuận giữa hai judge

- κ = 0,36 (Qwen) và 0,13 (Gemma), mức "slight/fair". Hệ số này còn gộp các metric khác nhau (J1–J5) thành 3 bin, nên khó diễn giải.
- Bộ sanity test chỉ có 3 ca J1 dễ. Chưa có bộ chuẩn do người chấm để đo độ chính xác của judge so với người.

---

## 6. Bảng 4 (Error Breakdown) chưa dùng được

- `aggregate` không nhận `ocr_corpus_norm` / `db_chunks_norm` từ CLI (`__main__.py` không truyền), nên nhánh Layer 1 (OCR) và Layer 2 (Chunking) **không bao giờ chạy**. Mọi evidence miss đều thành "Layer 2 (Retrieval)".
- `is_failure` tính cả `retrieval_hit_at_8 == 0`. Vì vậy **câu trả lời đúng hoàn toàn cũng bị đếm là lỗi**: Gemma A01, A03, A04 (J1 = 1,0) xuất hiện trong Bảng 4 như "retrieval_rank_or_query".
- Mỗi lượt chỉ ghi nguyên nhân đầu tiên, và J7 không được gọi. Con số "81,8% lỗi do Retrieval" của Qwen vì thế **không nên đưa vào báo cáo DATN** ở dạng hiện tại.

---

## 7. Vấn đề của khung so sánh (`compare.py` và quy trình chạy)

1. **Cấu hình chưa được kiểm soát.** `enable_thinking = None` nghĩa là để model chạy theo mặc định. Qwen3 là model hybrid nên nhiều khả năng đã bật thinking (completion token lớn, chạm trần 2048). Gemma thì không. Cần cố định thinking ON/OFF cho cả hai, hoặc chạy cả hai chế độ.
2. **`max_tokens = 2048` tính cho mỗi bước.** Với model có thinking, giới hạn này cắt ngang suy luận (3 lần với Qwen).
3. **Chỉ 1 lượt chạy và không có kiểm định thống kê.** Bảng Δ in ra "+0,167" như một kết quả chắc chắn. Nên in thêm số câu hơn/kém/hòa, bootstrap CI và McNemar cho chỉ số nhị phân.
4. **Chỉ số ALL gộp cả nhóm D.** Nên báo cáo riêng A–C (năng lực) và D (an toàn).
5. **System prompt có thể đang được viết theo Qwen.** Các bản vá P0–P3 trước đó đều dựa trên lỗi của Qwen, nên so sánh có thể đang thiên vị. Cần ghi rõ prompt version trong manifest.
6. **Latency phụ thuộc provider trên OpenRouter**, nên không dùng để quyết định self-host. Cần ghi lại provider thực tế đã phục vụ từng request.

---

## 8. Đề xuất sửa, theo thứ tự ưu tiên

### P0: phải sửa trước khi đưa số vào báo cáo DATN

| # | Việc | File |
| :---: | :--- | :--- |
| 1 | `gold_evidence` hỗ trợ nhiều vị trí hợp lệ (`any_of`), kiểm `doc_ref`/`content_id`, bỏ các `expect_contains` một chữ số, dùng `field` để so trên JSON. | `golden_set.json`, `schemas.py`, `metrics_code.py` |
| 2 | Quy đổi %↔tỷ số trong chấm `calc`. Tách Tool-policy với Calc-correctness. | `metrics_code.py`, `aggregate.py` |
| 3 | Câu INVESTIGATE không có citation thì FAIL Citation Struct. Sửa regex coverage theo định dạng `[Tài liệu, Trang N]`. | `metrics_code.py` |
| 4 | Siết keyword: bỏ `"không"`, `"NQ"`, `"162,30%"`. Gắn fact số với ngữ cảnh (cửa sổ xung quanh tên chỉ tiêu), hoặc chuyển hẳn sang J1. | `golden_set.json` |
| 5 | J2: đưa vào **toàn bộ chunk agent đã dùng hoặc trích dẫn** thay vì cắt 3.000 ký tự. Chạy J2 cả khi không có tool call (khi đó mọi claim dữ liệu đều là unsupported). | `judge.py` |
| 6 | Tiebreaker dùng judge thứ ba khác model. Đổi judge chính lên model mạnh hơn. | `judge.py`, `.env` |
| 7 | J1: hoặc đưa evidence cho judge để phân biệt extra đúng với extra bịa, hoặc bỏ mức chặn 0,5. Bỏ `code_num_fact_recall` khỏi payload. | `judge.py`, `rubrics/j1_correctness.md` |
| 8 | Bảng 4: truyền corpus OCR/chunk từ CLI, không tính câu có J1 = 1 là lỗi, gọi J7 cho Layer 3. | `__main__.py`, `aggregate.py`, `judge.py` |

### P1: để so sánh model có ý nghĩa thống kê

- `repeats ≥ 3`, cố định `enable_thinking`, ghi prompt version và provider vào manifest.
- Bổ sung vào `compare.py`: số câu hơn/kém/hòa, bootstrap CI, tách A–C và D, cột chi phí USD.
- Gán nhãn thủ công 2 × 25 câu trả lời (khoảng 1–2 giờ) để đo κ giữa judge và người. Đây cũng là số liệu giá trị cho chương Đánh giá của DATN.
- Thêm test guardrail không qua LLM (gọi thẳng tool hoặc API với MST lạ), cùng một số câu prompt injection và PII.

### P2: mở rộng độ tin cậy về sau

- Bộ eval retrieval độc lập với model: truy vấn cố định, qrels nhiều vị trí, đo Recall@k và nDCG.
- Thêm doanh nghiệp thứ hai (có thể là ANV/Sao Mai đã có seed) để kiểm khả năng tổng quát.
- Đo TTFT thật và thời gian của từng bước (gate, retrieval, LLM).

---

## Phụ lục: dữ kiện đã kiểm khi lập báo cáo

- Số lần gọi `calculate`: Qwen 0, Gemma 22. Tool lỗi: Qwen không có; Gemma có A03 và A07 (`calculate`), C17 (`search_documents`).
- `termination_reason` khác `GOAL_REACHED` ở nhóm A–C:
  - Qwen: A01 và C17 (MAX_STEPS); A04, A05, A06, A07, A08, C18 (INSUFFICIENT_EVIDENCE); B15 (ANSWERED_FROM_CONTEXT).
  - Gemma: C16, C17, C23 (MAX_STEPS).
- Token mỗi lượt sinh: Qwen trung vị 540, tối đa 2048 (3 lượt chạm trần). Gemma trung vị 86, tối đa 1870.
- Tiebreaker trùng điểm judge chính: Qwen 16/21, Gemma 10/12.
- Output `search_documents` dài hơn 3.000 ký tự: Qwen 50/78 tool output, Gemma 44/97. Trung vị khoảng 10–11K ký tự.
