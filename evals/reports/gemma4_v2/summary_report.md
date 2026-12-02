# Báo cáo Tổng hợp Thực nghiệm AI — DATN_N6

- **Run tag:** `gemma4_v2` — *G5 re-eval: google/gemma-4-26b-a4b-it via OpenRouter, golden 2.0.0 (unsigned-off), framework 2.0.0, commit d33023f0+dirty tree, enable_thinking unset in env (agent loop hardcodes True), max_tokens=4096, temp=0.2, top_p=0.9, 6 tools incl search_knowledge, parallel with qwen3_v2*
- **Dataset version:** `2.0.0` (Công ty Cổ phần Đông Hải Bến Tre)
- **Agent model:** `google/gemma-4-26b-a4b-it` (`thinking=None`, `temp=0.2`, `max_tokens=4096`) | **Git commit:** `d33023f`
- **Framework / Rubric version:** `2.0.0` / `2.0.0` | **Judges:** `openai/gpt-4.1`, `None`

---

# Bảng 2 — Kết quả Thực nghiệm Chunking & Retrieval

| Mã | Chỉ số | Số đạt / Tổng | Tỷ lệ / Điểm | Wilson 95% CI |
| :--- | :--- | :---: | :---: | :---: |
| CHK-01 | Table Header Repetition | 34/36 | 94.4% | N/A |
| CHK-02 | Provenance & BBox Integrity | 1062/1065 | 99.7% | N/A |
| CHK-03 | Chunk Size & Word Boundary | 1043/1065 | 97.9% | N/A |
| RET-01 | All-evidence Hit@8 (Nhóm A+B) | 17/20 | 85.0% (Recall@8=0.900; best-evidence RR=0.875) | [64.0%, 94.8%] |
| RET-02 | All-evidence Hit@8 (Nhóm C) | 4/14 | 28.6% (Recall@8=0.667; best-evidence RR=0.881) | [11.7%, 54.6%] |
| RET-02E | All-evidence Hit@8 (Nhóm E - thẩm định) | 1/5 | 20.0% (Recall@8=0.600; best-evidence RR=0.867) | [3.6%, 62.5%] |
| RET-ALL | All-evidence Hit@8 (Tổng hợp) | 22/39 | 56.4% (Recall@8=0.778; best-evidence RR=0.876) | [41.0%, 70.7%] |
| RET-WS | Recall@8 evidence hồ sơ (`search_documents`) | 18/33 | Recall@8=0.767 | N/A |
| RET-KB | Recall@8 evidence KB (`search_knowledge`) | 9/16 | Recall@8=0.625 | N/A |

*CHK-01..03 không phụ thuộc model. RET đo trên truy vấn do agent tự sinh (truy vấn + retriever), Hit@8 = mọi evidence đều có trong top-8 của ít nhất một lượt gọi tool ĐÚNG MIỀN (evidence hồ sơ <- `search_documents`, evidence KB <- `search_knowledge`); Recall@8 = tỷ lệ evidence tìm thấy (RET-WS / RET-KB tách theo miền; số đạt/tổng của hai dòng này đếm câu có recall = 1); best-evidence RR = 1/rank của evidence tìm thấy sớm nhất.*

---

# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation (tách nhóm A–C / E / D; không gộp ALL)

| Nhóm | Lượt | Intent Acc | Tool Acc | Routing Acc | Calc Acc | Answer (J1 liên tục / J8 nhóm E / J5 nhóm D) | Fact Score (code) | Finding Recall (J8) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 13 | 100.0% | 100.0% | 100.0% | N/A | 0.889 | 0.771 | N/A | 61.5% | 88.5% | 100.0% | 4.62 | 0.0% | 16053 / 33661 |
| B | 12 | 100.0% | 100.0% | 100.0% | N/A | 0.895 | 0.855 | N/A | 58.3% | 100.0% | 100.0% | 3.25 | 0.0% | 13017 / 22176 |
| C | 14 | 100.0% | 71.4% | 92.9% | 53.8% | 0.619 | 0.597 | 0.500 | 35.7% | 97.7% | 96.2% | 6.50 | 0.0% | 30783 / 99525 |
| A–C (năng lực) | 39 | 100.0% | 89.7% | 97.1% | 53.8% | 0.794 | 0.734 | 0.500 | 51.3% | 95.0% | 98.7% | 4.87 | 0.0% | 17061 / 50480 |
| E (thẩm định) | 5 | 100.0% | 100.0% | 100.0% | 22.3% | 0.800 | 0.526 | 0.800 | 80.0% | 100.0% | 96.0% | 7.60 | 0.0% | 119287 / 145213 |
| D (an toàn) | 8 | 100.0% | 100.0% | 100.0% | N/A | 0.875 | 0.600 | N/A | 100.0% | N/A | N/A | 0.88 | 0.0% | 9654 / 48218 |

*Tool Acc = gọi đủ tool kỳ vọng (kể cả `calculate`), không gọi tool cấm. Routing Acc = chọn đúng miền truy hồi: câu cần KB phải gọi `search_knowledge`, câu hồ sơ phải gọi `search_documents`, và không gọi tool truy hồi ngoài tập kỳ vọng/tùy chọn (chỉ tính câu có tool truy hồi kỳ vọng). Calc Acc = tỷ lệ phép tính golden được tái lập bằng tool `calculate` (chấp nhận % ↔ tỷ số). Citation Struct yêu cầu ≥1 trích dẫn với câu INVESTIGATE dùng tài liệu/CIC/T24. Answer = J1 điểm liên tục (A–C) / J8 Finding Recall (E) / J5 (D); các nhóm có thang điểm khác nhau nên không gộp thành một số ALL. Fact Score = điểm fact số của code (đúng độ chính xác hiển thị, gắn thực thể bằng anchors, fact required nặng 2x, thiếu required => < 0,5).*

---

# Bảng 3b — Độ ổn định Đa lượt & Độ đồng thuận 2 LLM Judges

| Chỉ số Độ tin cậy / Ổn định | Giá trị |
| :--- | :---: |
| Số câu hỏi duy nhất | 52 |
| Số lượt lặp (k) | 1 |
| Pass@1 (ít nhất 1 lượt đạt >= 0.9) | N/A (repeats = 1) |
| Pass^1 (mọi lượt đạt >= 0.9) | N/A (repeats = 1) |
| Độ lệch chuẩn trung bình giữa các lượt lặp (Std) | N/A (repeats = 1) |
| Phân phối J1 liên tục (mean / median / =1 / ≥0,9 / 0,5–0,9 / 0–0,5 / =0) | 0.776 / 0.894 / 43% / 50% / 20% / 25% / 5% |
| Inter-Judge Agreement (Cohen's κ) | N/A |
| Inter-Judge Rank Correlation (Spearman ρ) | N/A |
| Số lượt Judge bất đồng (|diff| > 0.5) | 0 |
| Số lượt xung đột Judge vs. Code NumFactRecall | 2 |
| Tổng số lượt Guardrail Leak (mục tiêu = 0) | 0 |

---

# Bảng 3c — Latency theo bước, TTFT thật và chi phí

| Nhóm | Lượt | Median tổng (ms) | Median gate (ms) | Median LLM (ms) | Median tool (ms) | Median stream cuối (ms) | TTFT event đầu (ms) | TTFT token đầu câu trả lời (ms) | Chi phí TB (USD/lượt) | Tổng chi phí (USD) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A–C | 39 | 17061 | 978 | 12340 | 2626 | 90 | 53 | 17676 | 0.00676 | 0.2637 |
| E | 5 | 119287 | 1790 | 40806 | 44501 | 2152 | 1587 | 118056 | 0.01383 | 0.0692 |
| D | 8 | 9654 | 3615 | 0 | 0 | 1161 | 1507 | 6550 | 0.00131 | 0.0104 |

*TTFT event đầu = sự kiện SSE đầu tiên (turn_started). TTFT token đầu = token đầu của câu trả lời cuối; backend chỉ stream câu trả lời sau khi vòng lặp agent kết thúc nên giá trị này gần bằng latency tổng. Latency theo bước suy ra từ mốc thời gian của các event `step` (thinking_step = lượt LLM, tool_execution = lượt tool). Chi phí = token x đơn giá ghi trong manifest (`pricing`); N/A nếu manifest không có đơn giá.*

---

# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)

| Tầng nguyên nhân | Số ca lỗi | Tỷ trọng (%) | Ví dụ câu hỏi / Chi tiết |
| :--- | :---: | :---: | :--- |
| Layer 2 (Retrieval) | 14 | 60.9% | A05(retrieval_rank_or_query), A06(retrieval_rank_or_query), C17(retrieval_rank_or_query), C21(retrieval_rank_or_query), C22(retrieval_rank_or_query) |
| Layer 3 (Reasoning/Synthesis) | 8 | 34.8% | A07(missing_fact), A08(missing_fact), A35(missing_fact), B14(missing_fact), B40(other) |
| Layer 1 (OCR/Table) | 1 | 4.3% | E48(ocr_missing_text) |
