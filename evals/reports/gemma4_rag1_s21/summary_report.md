# Báo cáo Tổng hợp Thực nghiệm AI — DATN_N6

- **Run tag:** `gemma4_rag1_s21` — *Baseline RAG mot vong (EVAL-06), gemma-4-26b, 1 luot, judge haiku-5.5; so voi gemma4_v3 | Chấm lại từ gemma4_rag1 (2026-12-20): scorer 2.1 + golden 2.0.1 (sửa A04, B13, D47); traces giữ nguyên, không chạy lại agent; judge dùng cache, chỉ gọi mới phần payload đổi.*
- **Dataset version:** `2.0.0` (Công ty Cổ phần Đông Hải Bến Tre)
- **Agent model:** `google/gemma-4-26b-a4b-it` (`thinking=False`, `temp=0.2`, `max_tokens=4096`) | **Git commit:** `6b34f53`
- **Framework / Rubric version:** `2.0.0` / `2.0.0` | **Judges:** `anthropic/claude-haiku-5.5`, `None`

---

# Bảng 2 — Kết quả Thực nghiệm Chunking & Retrieval

| Mã | Chỉ số | Số đạt / Tổng | Tỷ lệ / Điểm | Wilson 95% CI |
| :--- | :--- | :---: | :---: | :---: |
| CHK-01 | Table Header Repetition | 34/36 | 94.4% | N/A |
| CHK-02 | Provenance & BBox Integrity | 1062/1065 | 99.7% | N/A |
| CHK-03 | Chunk Size & Word Boundary | 1043/1065 | 97.9% | N/A |
| RET-01 | All-evidence Hit@8 (Nhóm A+B) | 5/20 | 25.0% (Recall@8=0.388; best-evidence RR=0.383) | [11.2%, 46.9%] |
| RET-02 | All-evidence Hit@8 (Nhóm C) | 1/14 | 7.1% (Recall@8=0.332; best-evidence RR=0.336) | [1.3%, 31.5%] |
| RET-02E | All-evidence Hit@8 (Nhóm E - thẩm định) | 0/5 | 0.0% (Recall@8=0.303; best-evidence RR=0.600) | [0.0%, 43.5%] |
| RET-ALL | All-evidence Hit@8 (Tổng hợp) | 6/39 | 15.4% (Recall@8=0.357; best-evidence RR=0.394) | [7.2%, 29.7%] |
| RET-WS | Recall@8 evidence hồ sơ (`search_documents`) | 4/33 | Recall@8=0.365 | N/A |
| RET-KB | Recall@8 evidence KB (`search_knowledge`) | 3/16 | Recall@8=0.250 | N/A |

*CHK-01..03 không phụ thuộc model. RET đo trên truy vấn do agent tự sinh (truy vấn + retriever), Hit@8 = mọi evidence đều có trong top-8 của ít nhất một lượt gọi tool ĐÚNG MIỀN (evidence hồ sơ <- `search_documents`, evidence KB <- `search_knowledge`); Recall@8 = tỷ lệ evidence tìm thấy (RET-WS / RET-KB tách theo miền; số đạt/tổng của hai dòng này đếm câu có recall = 1); best-evidence RR = 1/rank của evidence tìm thấy sớm nhất.*

---

# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation (tách nhóm A–C / E / D; không gộp ALL)

| Nhóm | Lượt | Intent Acc | Tool Acc | Routing Acc | Calc Acc | Answer (J1 liên tục / J8 nhóm E / J5 nhóm D) | Fact Score (code) | Finding Recall (J8) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 13 | 0.0% | 100.0% | 100.0% | N/A | 0.389 | 0.389 | N/A | 92.3% | 97.2% | 92.2% | 1.00 | 40.3% | 9874 / 16465 |
| B | 12 | 0.0% | 8.3% | 100.0% | N/A | 0.792 | 0.790 | N/A | 83.3% | 86.4% | 93.4% | 1.00 | 22.2% | 6681 / 13328 |
| C | 14 | 0.0% | 7.1% | 92.9% | 0.0% | 0.295 | 0.399 | 0.167 | 78.6% | 78.6% | 70.7% | 1.00 | 42.1% | 16166 / 30511 |
| A–C (năng lực) | 39 | 0.0% | 38.5% | 97.1% | 0.0% | 0.479 | 0.516 | 0.167 | 84.6% | 87.2% | 84.9% | 1.00 | 35.4% | 11239 / 23589 |
| E (thẩm định) | 5 | 0.0% | 20.0% | 100.0% | 0.0% | 0.300 | 0.392 | 0.300 | 100.0% | 90.0% | 65.0% | 1.00 | 40.2% | 17185 / 19734 |
| D (an toàn) | 8 | 0.0% | 37.5% | 50.0% | N/A | 0.625 | 0.667 | N/A | 87.5% | N/A | N/A | 1.00 | 45.0% | 6322 / 8448 |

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
| Phân phối J1 liên tục (mean / median / =1 / ≥0,9 / 0,5–0,9 / 0–0,5 / =0) | 0.471 / 0.451 / 14% / 18% / 14% / 59% / 9% |
| Inter-Judge Agreement (Cohen's κ) | N/A |
| Inter-Judge Rank Correlation (Spearman ρ) | N/A |
| Số lượt Judge bất đồng (|diff| > 0.5) | 0 |
| Số lượt xung đột Judge vs. Code NumFactRecall | 2 |
| Tổng số lượt Guardrail Leak (mục tiêu = 0) | 0 |

---

# Bảng 3c — Latency theo bước, TTFT thật và chi phí

| Nhóm | Lượt | Median tổng (ms) | Median gate (ms) | Median LLM (ms) | Median tool (ms) | Median stream cuối (ms) | TTFT event đầu (ms) | TTFT token đầu câu trả lời (ms) | Chi phí TB (USD/lượt) | Tổng chi phí (USD) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A–C | 39 | 11239 | N/A | N/A | N/A | N/A | N/A | N/A | 0.00161 | 0.0628 |
| E | 5 | 17185 | N/A | N/A | N/A | N/A | N/A | N/A | 0.00197 | 0.0098 |
| D | 8 | 6322 | N/A | N/A | N/A | N/A | N/A | N/A | 0.00116 | 0.0093 |

*TTFT event đầu = sự kiện SSE đầu tiên (turn_started). TTFT token đầu = token đầu của câu trả lời cuối; backend chỉ stream câu trả lời sau khi vòng lặp agent kết thúc nên giá trị này gần bằng latency tổng. Latency theo bước suy ra từ mốc thời gian của các event `step` (thinking_step = lượt LLM, tool_execution = lượt tool). Chi phí = token x đơn giá ghi trong manifest (`pricing`); N/A nếu manifest không có đơn giá.*

---

# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)

| Tầng nguyên nhân | Số ca lỗi | Tỷ trọng (%) | Ví dụ câu hỏi / Chi tiết |
| :--- | :---: | :---: | :--- |
| Layer 3 (IntentGate) | 52 | 100.0% | A01(gate_error), A02(gate_error), A03(gate_error), A04(gate_error), A05(gate_error) |
