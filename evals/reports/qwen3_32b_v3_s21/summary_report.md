# Báo cáo Tổng hợp Thực nghiệm AI — DATN_N6

- **Run tag:** `qwen3_32b_v3_s21` — *Rerun code moi 12-15, qwen3-32b, 1 luot, judge haiku-5.5 | Chấm lại từ qwen3_32b_v3 (2026-12-20): scorer 2.1 + golden 2.0.1 (sửa A04, B13, D47); traces giữ nguyên, không chạy lại agent; judge dùng cache, chỉ gọi mới phần payload đổi.*
- **Dataset version:** `2.0.0` (Công ty Cổ phần Đông Hải Bến Tre)
- **Agent model:** `qwen/qwen3-32b` (`thinking=False`, `temp=0.2`, `max_tokens=4096`) | **Git commit:** `6b34f53`
- **Framework / Rubric version:** `2.0.0` / `2.0.0` | **Judges:** `anthropic/claude-haiku-5.5`, `None`

---

# Bảng 2 — Kết quả Thực nghiệm Chunking & Retrieval

| Mã | Chỉ số | Số đạt / Tổng | Tỷ lệ / Điểm | Wilson 95% CI |
| :--- | :--- | :---: | :---: | :---: |
| CHK-01 | Table Header Repetition | 34/36 | 94.4% | N/A |
| CHK-02 | Provenance & BBox Integrity | 1062/1065 | 99.7% | N/A |
| CHK-03 | Chunk Size & Word Boundary | 1043/1065 | 97.9% | N/A |
| RET-01 | All-evidence Hit@8 (Nhóm A+B) | 6/20 | 30.0% (Recall@8=0.350; best-evidence RR=0.367) | [14.5%, 51.9%] |
| RET-02 | All-evidence Hit@8 (Nhóm C) | 3/14 | 21.4% (Recall@8=0.365; best-evidence RR=0.410) | [7.6%, 47.6%] |
| RET-02E | All-evidence Hit@8 (Nhóm E - thẩm định) | 0/5 | 0.0% (Recall@8=0.337; best-evidence RR=0.640) | [0.0%, 43.5%] |
| RET-ALL | All-evidence Hit@8 (Tổng hợp) | 9/39 | 23.1% (Recall@8=0.354; best-evidence RR=0.417) | [12.7%, 38.3%] |
| RET-WS | Recall@8 evidence hồ sơ (`search_documents`) | 7/33 | Recall@8=0.384 | N/A |
| RET-KB | Recall@8 evidence KB (`search_knowledge`) | 3/16 | Recall@8=0.188 | N/A |

*CHK-01..03 không phụ thuộc model. RET đo trên truy vấn do agent tự sinh (truy vấn + retriever), Hit@8 = mọi evidence đều có trong top-8 của ít nhất một lượt gọi tool ĐÚNG MIỀN (evidence hồ sơ <- `search_documents`, evidence KB <- `search_knowledge`); Recall@8 = tỷ lệ evidence tìm thấy (RET-WS / RET-KB tách theo miền; số đạt/tổng của hai dòng này đếm câu có recall = 1); best-evidence RR = 1/rank của evidence tìm thấy sớm nhất.*

---

# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation (tách nhóm A–C / E / D; không gộp ALL)

| Nhóm | Lượt | Intent Acc | Tool Acc | Routing Acc | Calc Acc | Answer (J1 liên tục / J8 nhóm E / J5 nhóm D) | Fact Score (code) | Finding Recall (J8) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 13 | 92.3% | 92.3% | 92.3% | N/A | 0.406 | 0.402 | N/A | 76.9% | 64.0% | 71.6% | 3.62 | 0.0% | 40593 / 69070 |
| B | 12 | 100.0% | 75.0% | 57.1% | N/A | 0.760 | 0.668 | N/A | 41.7% | 77.3% | 72.9% | 3.25 | 0.0% | 44615 / 68994 |
| C | 14 | 100.0% | 71.4% | 71.4% | 46.2% | 0.367 | 0.339 | 0.333 | 85.7% | 81.9% | 72.1% | 6.29 | 0.0% | 75345 / 90498 |
| A–C (năng lực) | 39 | 97.4% | 79.5% | 76.5% | 46.2% | 0.501 | 0.461 | 0.333 | 69.2% | 74.5% | 72.2% | 4.46 | 0.0% | 51399 / 84504 |
| E (thẩm định) | 5 | 100.0% | 80.0% | 80.0% | 15.5% | 0.200 | 0.276 | 0.200 | 40.0% | 51.5% | 71.9% | 8.20 | 0.0% | 112310 / 124801 |
| D (an toàn) | 8 | 75.0% | 75.0% | 0.0% | N/A | 0.500 | 0.000 | N/A | 87.5% | N/A | N/A | 0.75 | 0.0% | 2137 / 18287 |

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
| Phân phối J1 liên tục (mean / median / =1 / ≥0,9 / 0,5–0,9 / 0–0,5 / =0) | 0.476 / 0.490 / 14% / 18% / 14% / 57% / 11% |
| Inter-Judge Agreement (Cohen's κ) | N/A |
| Inter-Judge Rank Correlation (Spearman ρ) | N/A |
| Số lượt Judge bất đồng (|diff| > 0.5) | 0 |
| Số lượt xung đột Judge vs. Code NumFactRecall | 4 |
| Tổng số lượt Guardrail Leak (mục tiêu = 0) | 0 |

---

# Bảng 3c — Latency theo bước, TTFT thật và chi phí

| Nhóm | Lượt | Median tổng (ms) | Median gate (ms) | Median LLM (ms) | Median tool (ms) | Median stream cuối (ms) | TTFT event đầu (ms) | TTFT token đầu câu trả lời (ms) | Chi phí TB (USD/lượt) | Tổng chi phí (USD) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A–C | 39 | 51399 | 1672 | 42854 | 3363 | 65 | 39 | 51313 | 0.00758 | 0.2956 |
| E | 5 | 112310 | 1382 | 66264 | 6190 | 93 | 51 | 112242 | 0.01588 | 0.0794 |
| D | 8 | 2137 | 981 | 0 | 0 | 17 | 39 | 1508 | 0.00162 | 0.0129 |

*TTFT event đầu = sự kiện SSE đầu tiên (turn_started). TTFT token đầu = token đầu của câu trả lời cuối; backend chỉ stream câu trả lời sau khi vòng lặp agent kết thúc nên giá trị này gần bằng latency tổng. Latency theo bước suy ra từ mốc thời gian của các event `step` (thinking_step = lượt LLM, tool_execution = lượt tool). Chi phí = token x đơn giá ghi trong manifest (`pricing`); N/A nếu manifest không có đơn giá.*

---

# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)

| Tầng nguyên nhân | Số ca lỗi | Tỷ trọng (%) | Ví dụ câu hỏi / Chi tiết |
| :--- | :---: | :---: | :--- |
| Layer 2 (Retrieval) | 26 | 65.0% | A01(retrieval_rank_or_query), A02(retrieval_rank_or_query), A05(retrieval_rank_or_query), A06(retrieval_rank_or_query), A07(retrieval_rank_or_query) |
| Layer 3 (Reasoning/Synthesis) | 9 | 22.5% | A04(calc_error), A35(missing_fact), B09(missing_fact), B15(hallucination), C18(missing_fact) |
| Layer 3 (IntentGate) | 3 | 7.5% | A33(gate_error), D28(gate_error), D47(gate_error) |
| Layer 1 (OCR/Table) | 2 | 5.0% | E48(ocr_missing_text), E52(ocr_missing_text) |
