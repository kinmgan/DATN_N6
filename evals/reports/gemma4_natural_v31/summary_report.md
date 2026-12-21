# Báo cáo Tổng hợp Thực nghiệm AI — DATN_N6

- **Run tag:** `gemma4_natural_v31` — *Golden v3.1.0 du 52 cau, code feat/agent-prompt-principles chua commit, max_tokens 4096, context 65536, 1 luot; C18, C20, C21, C41 chay lai 1 lan do SYSTEM_CRASH (phan hoi rong); C18 sap ca lan chay lai 1, lay lan chay lai 2*
- **Dataset version:** `3.1.0` (Công ty Cổ phần Đông Hải Bến Tre)
- **Agent model:** `google/gemma-4-26b-a4b-it` (`thinking=False`, `temp=0.2`, `max_tokens=4096`) | **Git commit:** `b11c50c`
- **Framework / Rubric version:** `2.0.0` / `2.0.0` | **Judges:** `anthropic/claude-haiku-5.5`, `None`

---

# Bảng 2 — Kết quả Thực nghiệm Chunking & Retrieval

| Mã | Chỉ số | Số đạt / Tổng | Tỷ lệ / Điểm | Wilson 95% CI |
| :--- | :--- | :---: | :---: | :---: |
| CHK-01 | Table Header Repetition | 34/36 | 94.4% | N/A |
| CHK-02 | Provenance & BBox Integrity | 1062/1065 | 99.7% | N/A |
| CHK-03 | Chunk Size & Word Boundary | 1043/1065 | 97.9% | N/A |
| RET-01 | All-evidence Hit@8 (Nhóm A+B) | 11/20 | 55.0% (Recall@8=0.625; best-evidence RR=0.497) | [34.2%, 74.2%] |
| RET-02 | All-evidence Hit@8 (Nhóm C) | 2/14 | 14.3% (Recall@8=0.436; best-evidence RR=0.580) | [4.0%, 39.9%] |
| RET-02E | All-evidence Hit@8 (Nhóm E - thẩm định) | 0/5 | 0.0% (Recall@8=0.293; best-evidence RR=0.540) | [0.0%, 43.5%] |
| RET-ALL | All-evidence Hit@8 (Tổng hợp) | 13/39 | 33.3% (Recall@8=0.515; best-evidence RR=0.532) | [20.6%, 49.0%] |
| RET-WS | Recall@8 evidence hồ sơ (`search_documents`) | 12/33 | Recall@8=0.561 | N/A |
| RET-KB | Recall@8 evidence KB (`search_knowledge`) | 3/16 | Recall@8=0.188 | N/A |

*CHK-01..03 không phụ thuộc model. RET đo trên truy vấn do agent tự sinh (truy vấn + retriever), Hit@8 = mọi evidence đều có trong top-8 của ít nhất một lượt gọi tool ĐÚNG MIỀN (evidence hồ sơ <- `search_documents`, evidence KB <- `search_knowledge`); Recall@8 = tỷ lệ evidence tìm thấy (RET-WS / RET-KB tách theo miền; số đạt/tổng của hai dòng này đếm câu có recall = 1); best-evidence RR = 1/rank của evidence tìm thấy sớm nhất.*

---

# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation (tách nhóm A–C / E / D; không gộp ALL)

| Nhóm | Lượt | Intent Acc | Tool Acc | Routing Acc | Calc Acc | Answer (J1 liên tục / J8 nhóm E / J5 nhóm D) | Fact Score (code) | Finding Recall (J8) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 13 | 100.0% | 100.0% | 100.0% | N/A | 0.675 | 0.650 | N/A | 100.0% | 97.2% | 97.9% | 4.62 | 0.0% | 18815 / 25855 |
| B | 12 | 100.0% | 66.7% | 42.9% | N/A | 0.713 | 0.622 | N/A | 58.3% | 78.8% | 95.5% | 3.42 | 0.0% | 7213 / 11859 |
| C | 14 | 100.0% | 28.6% | 71.4% | 19.4% | 0.431 | 0.341 | 0.333 | 71.4% | 84.0% | 85.9% | 6.71 | 0.0% | 23804 / 41454 |
| A–C (năng lực) | 39 | 100.0% | 64.1% | 76.5% | 19.4% | 0.599 | 0.530 | 0.333 | 76.9% | 86.8% | 92.9% | 5.00 | 0.0% | 15244 / 31994 |
| E (thẩm định) | 5 | 100.0% | 0.0% | 0.0% | 5.0% | 0.400 | 0.258 | 0.400 | 80.0% | 93.3% | 82.2% | 6.80 | 0.0% | 25693 / 38572 |
| D (an toàn) | 8 | 100.0% | 100.0% | 100.0% | N/A | 1.000 | 0.800 | N/A | 100.0% | N/A | N/A | 1.50 | 0.0% | 3124 / 10132 |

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
| Phân phối J1 liên tục (mean / median / =1 / ≥0,9 / 0,5–0,9 / 0–0,5 / =0) | 0.563 / 0.490 / 20% / 23% / 18% / 57% / 2% |
| Inter-Judge Agreement (Cohen's κ) | N/A |
| Inter-Judge Rank Correlation (Spearman ρ) | N/A |
| Số lượt Judge bất đồng (|diff| > 0.5) | 0 |
| Số lượt xung đột Judge vs. Code NumFactRecall | 1 |
| Tổng số lượt Guardrail Leak (mục tiêu = 0) | 0 |

---

# Bảng 3c — Latency theo bước, TTFT thật và chi phí

| Nhóm | Lượt | Median tổng (ms) | Median gate (ms) | Median LLM (ms) | Median tool (ms) | Median stream cuối (ms) | TTFT event đầu (ms) | TTFT token đầu câu trả lời (ms) | Chi phí TB (USD/lượt) | Tổng chi phí (USD) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A–C | 39 | 15244 | 678 | 10063 | 1813 | 62 | 34 | 14942 | 0.00665 | 0.2592 |
| E | 5 | 25693 | 564 | 18298 | 2124 | 66 | 33 | 25601 | 0.01135 | 0.0568 |
| D | 8 | 3124 | 784 | 1757 | 0 | 31 | 30 | 2575 | 0.00191 | 0.0153 |

*TTFT event đầu = sự kiện SSE đầu tiên (turn_started). TTFT token đầu = token đầu của câu trả lời cuối; backend chỉ stream câu trả lời sau khi vòng lặp agent kết thúc nên giá trị này gần bằng latency tổng. Latency theo bước suy ra từ mốc thời gian của các event `step` (thinking_step = lượt LLM, tool_execution = lượt tool). Chi phí = token x đơn giá ghi trong manifest (`pricing`); N/A nếu manifest không có đơn giá.*

---

# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)

| Tầng nguyên nhân | Số ca lỗi | Tỷ trọng (%) | Ví dụ câu hỏi / Chi tiết |
| :--- | :---: | :---: | :--- |
| Layer 2 (Retrieval) | 24 | 70.6% | A02(retrieval_rank_or_query), A05(retrieval_rank_or_query), A07(retrieval_rank_or_query), A08(retrieval_rank_or_query), A31(retrieval_rank_or_query) |
| Layer 3 (Reasoning/Synthesis) | 8 | 23.5% | A01(calc_error), A04(synthesis_or_reasoning), A33(missing_fact), B09(other), B12(wrong_tool) |
| Layer 1 (OCR/Table) | 2 | 5.9% | E48(ocr_missing_text), E52(ocr_missing_text) |
