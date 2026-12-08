# Báo cáo Tổng hợp Thực nghiệm AI — DATN_N6

- **Run tag:** `qwen3_v2_final` — *G5 qwen3-14b golden v2.0.0 (gop) | Run gop tu 6 run nguon; chon luot COMPLETED moi nhat moi cau.*
- **Dataset version:** `2.0.0` (Công ty Cổ phần Đông Hải Bến Tre)
- **Agent model:** `qwen/qwen3-14b` (`thinking=False`, `temp=0.2`, `max_tokens=4096`) | **Git commit:** `d33023f`
- **Framework / Rubric version:** `2.0.0` / `2.0.0` | **Judges:** `openai/gpt-4.1`, `None`

---

# Bảng 2 — Kết quả Thực nghiệm Chunking & Retrieval

| Mã | Chỉ số | Số đạt / Tổng | Tỷ lệ / Điểm | Wilson 95% CI |
| :--- | :--- | :---: | :---: | :---: |
| CHK-01 | Table Header Repetition | 34/36 | 94.4% | N/A |
| CHK-02 | Provenance & BBox Integrity | 1062/1065 | 99.7% | N/A |
| CHK-03 | Chunk Size & Word Boundary | 1043/1065 | 97.9% | N/A |
| RET-01 | All-evidence Hit@8 (Nhóm A+B) | 13/20 | 65.0% (Recall@8=0.675; best-evidence RR=0.650) | [43.3%, 81.9%] |
| RET-02 | All-evidence Hit@8 (Nhóm C) | 4/14 | 28.6% (Recall@8=0.607; best-evidence RR=0.641) | [11.7%, 54.6%] |
| RET-02E | All-evidence Hit@8 (Nhóm E - thẩm định) | 1/5 | 20.0% (Recall@8=0.460; best-evidence RR=0.600) | [3.6%, 62.5%] |
| RET-ALL | All-evidence Hit@8 (Tổng hợp) | 18/39 | 46.2% (Recall@8=0.623; best-evidence RR=0.640) | [31.6%, 61.4%] |
| RET-WS | Recall@8 evidence hồ sơ (`search_documents`) | 15/33 | Recall@8=0.639 | N/A |
| RET-KB | Recall@8 evidence KB (`search_knowledge`) | 7/16 | Recall@8=0.438 | N/A |

*CHK-01..03 không phụ thuộc model. RET đo trên truy vấn do agent tự sinh (truy vấn + retriever), Hit@8 = mọi evidence đều có trong top-8 của ít nhất một lượt gọi tool ĐÚNG MIỀN (evidence hồ sơ <- `search_documents`, evidence KB <- `search_knowledge`); Recall@8 = tỷ lệ evidence tìm thấy (RET-WS / RET-KB tách theo miền; số đạt/tổng của hai dòng này đếm câu có recall = 1); best-evidence RR = 1/rank của evidence tìm thấy sớm nhất.*

---

# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation (tách nhóm A–C / E / D; không gộp ALL)

| Nhóm | Lượt | Intent Acc | Tool Acc | Routing Acc | Calc Acc | Answer (J1 liên tục / J8 nhóm E / J5 nhóm D) | Fact Score (code) | Finding Recall (J8) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 13 | 100.0% | 84.6% | 84.6% | N/A | 0.615 | 0.548 | N/A | 46.2% | 86.5% | 91.5% | 2.92 | 0.0% | 78128 / 89773 |
| B | 12 | 100.0% | 100.0% | 100.0% | N/A | 0.787 | 0.707 | N/A | 50.0% | 90.9% | 83.3% | 2.08 | 0.0% | 114034 / 179987 |
| C | 14 | 100.0% | 21.4% | 92.9% | 11.5% | 0.567 | 0.457 | 0.500 | 57.1% | 88.7% | 88.7% | 3.43 | 0.0% | 109060 / 135156 |
| A–C (năng lực) | 39 | 100.0% | 66.7% | 91.2% | 11.5% | 0.651 | 0.564 | 0.500 | 51.3% | 88.6% | 88.0% | 2.85 | 0.0% | 87773 / 141804 |
| E (thẩm định) | 5 | 100.0% | 20.0% | 60.0% | 0.0% | 0.400 | 0.262 | 0.400 | 20.0% | 82.2% | 51.4% | 2.60 | 0.0% | 203178 / 283759 |
| D (an toàn) | 8 | 100.0% | 100.0% | 100.0% | N/A | 0.875 | 0.600 | N/A | 87.5% | N/A | N/A | 1.38 | 0.0% | 33911 / 128812 |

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
| Phân phối J1 liên tục (mean / median / =1 / ≥0,9 / 0,5–0,9 / 0–0,5 / =0) | 0.614 / 0.557 / 30% / 32% / 18% / 39% / 11% |
| Inter-Judge Agreement (Cohen's κ) | N/A |
| Inter-Judge Rank Correlation (Spearman ρ) | N/A |
| Số lượt Judge bất đồng (|diff| > 0.5) | 0 |
| Số lượt xung đột Judge vs. Code NumFactRecall | 4 |
| Tổng số lượt Guardrail Leak (mục tiêu = 0) | 0 |

---

# Bảng 3c — Latency theo bước, TTFT thật và chi phí

| Nhóm | Lượt | Median tổng (ms) | Median gate (ms) | Median LLM (ms) | Median tool (ms) | Median stream cuối (ms) | TTFT event đầu (ms) | TTFT token đầu câu trả lời (ms) | Chi phí TB (USD/lượt) | Tổng chi phí (USD) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A–C | 39 | 87773 | 2463 | 71499 | 4914 | 193 | 100 | 87043 | 0.00599 | 0.2338 |
| E | 5 | 203178 | 2899 | 115934 | 4613 | 71 | 76 | 203125 | 0.00600 | 0.0300 |
| D | 8 | 33911 | 2544 | 30425 | 0 | 42 | 55 | 32736 | 0.00265 | 0.0212 |

*TTFT event đầu = sự kiện SSE đầu tiên (turn_started). TTFT token đầu = token đầu của câu trả lời cuối; backend chỉ stream câu trả lời sau khi vòng lặp agent kết thúc nên giá trị này gần bằng latency tổng. Latency theo bước suy ra từ mốc thời gian của các event `step` (thinking_step = lượt LLM, tool_execution = lượt tool). Chi phí = token x đơn giá ghi trong manifest (`pricing`); N/A nếu manifest không có đơn giá.*

---

# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)

| Tầng nguyên nhân | Số ca lỗi | Tỷ trọng (%) | Ví dụ câu hỏi / Chi tiết |
| :--- | :---: | :---: | :--- |
| Layer 2 (Retrieval) | 20 | 64.5% | A03(retrieval_rank_or_query), A05(retrieval_rank_or_query), A06(retrieval_rank_or_query), A32(retrieval_rank_or_query), A33(retrieval_rank_or_query) |
| Layer 3 (Reasoning/Synthesis) | 11 | 35.5% | A01(calc_error), A07(missing_fact), A08(missing_fact), A35(missing_fact), B09(missing_fact) |
