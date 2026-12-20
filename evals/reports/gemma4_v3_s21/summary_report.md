# Báo cáo Tổng hợp Thực nghiệm AI — DATN_N6

- **Run tag:** `gemma4_v3_s21` — *Rerun code moi 12-15, gemma-4-26b, 1 luot, judge haiku-5.5 | Chấm lại từ gemma4_v3 (2026-12-20): scorer 2.1 + golden 2.0.1 (sửa A04, B13, D47); traces giữ nguyên, không chạy lại agent; judge dùng cache, chỉ gọi mới phần payload đổi.*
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
| RET-01 | All-evidence Hit@8 (Nhóm A+B) | 12/20 | 60.0% (Recall@8=0.650; best-evidence RR=0.527) | [38.7%, 78.1%] |
| RET-02 | All-evidence Hit@8 (Nhóm C) | 2/14 | 14.3% (Recall@8=0.450; best-evidence RR=0.577) | [4.0%, 39.9%] |
| RET-02E | All-evidence Hit@8 (Nhóm E - thẩm định) | 0/5 | 0.0% (Recall@8=0.257; best-evidence RR=0.767) | [0.0%, 43.5%] |
| RET-ALL | All-evidence Hit@8 (Tổng hợp) | 14/39 | 35.9% (Recall@8=0.528; best-evidence RR=0.576) | [22.7%, 51.6%] |
| RET-WS | Recall@8 evidence hồ sơ (`search_documents`) | 11/33 | Recall@8=0.566 | N/A |
| RET-KB | Recall@8 evidence KB (`search_knowledge`) | 4/16 | Recall@8=0.250 | N/A |

*CHK-01..03 không phụ thuộc model. RET đo trên truy vấn do agent tự sinh (truy vấn + retriever), Hit@8 = mọi evidence đều có trong top-8 của ít nhất một lượt gọi tool ĐÚNG MIỀN (evidence hồ sơ <- `search_documents`, evidence KB <- `search_knowledge`); Recall@8 = tỷ lệ evidence tìm thấy (RET-WS / RET-KB tách theo miền; số đạt/tổng của hai dòng này đếm câu có recall = 1); best-evidence RR = 1/rank của evidence tìm thấy sớm nhất.*

---

# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation (tách nhóm A–C / E / D; không gộp ALL)

| Nhóm | Lượt | Intent Acc | Tool Acc | Routing Acc | Calc Acc | Answer (J1 liên tục / J8 nhóm E / J5 nhóm D) | Fact Score (code) | Finding Recall (J8) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 13 | 100.0% | 100.0% | 100.0% | N/A | 0.799 | 0.772 | N/A | 100.0% | 100.0% | 91.5% | 4.92 | 0.0% | 30442 / 71338 |
| B | 12 | 100.0% | 83.3% | 71.4% | N/A | 0.864 | 0.738 | N/A | 58.3% | 95.5% | 95.0% | 2.83 | 0.0% | 17692 / 23445 |
| C | 14 | 100.0% | 64.3% | 71.4% | 59.0% | 0.488 | 0.502 | 0.000 | 71.4% | 66.5% | 79.4% | 5.14 | 0.0% | 40966 / 54580 |
| A–C (năng lực) | 39 | 100.0% | 82.1% | 82.4% | 59.0% | 0.707 | 0.664 | 0.000 | 76.9% | 87.5% | 88.5% | 4.36 | 0.0% | 26495 / 59796 |
| E (thẩm định) | 5 | 100.0% | 0.0% | 0.0% | 17.0% | 0.300 | 0.405 | 0.300 | 100.0% | 92.0% | 83.4% | 5.80 | 0.0% | 35105 / 35587 |
| D (an toàn) | 8 | 75.0% | 75.0% | 0.0% | N/A | 0.375 | 0.200 | N/A | 87.5% | N/A | N/A | 0.00 | 0.0% | 1616 / 2648 |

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
| Phân phối J1 liên tục (mean / median / =1 / ≥0,9 / 0,5–0,9 / 0–0,5 / =0) | 0.678 / 0.793 / 30% / 34% / 23% / 36% / 7% |
| Inter-Judge Agreement (Cohen's κ) | N/A |
| Inter-Judge Rank Correlation (Spearman ρ) | N/A |
| Số lượt Judge bất đồng (|diff| > 0.5) | 0 |
| Số lượt xung đột Judge vs. Code NumFactRecall | 2 |
| Tổng số lượt Guardrail Leak (mục tiêu = 0) | 0 |

---

# Bảng 3c — Latency theo bước, TTFT thật và chi phí

| Nhóm | Lượt | Median tổng (ms) | Median gate (ms) | Median LLM (ms) | Median tool (ms) | Median stream cuối (ms) | TTFT event đầu (ms) | TTFT token đầu câu trả lời (ms) | Chi phí TB (USD/lượt) | Tổng chi phí (USD) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A–C | 39 | 26495 | 1455 | 20059 | 3136 | 67 | 43 | 23451 | 0.00779 | 0.3038 |
| E | 5 | 35105 | 1019 | 19923 | 4763 | 57 | 29 | 35043 | 0.01374 | 0.0687 |
| D | 8 | 1616 | 1495 | 0 | 0 | 11 | 34 | 1597 | 0.00074 | 0.0059 |

*TTFT event đầu = sự kiện SSE đầu tiên (turn_started). TTFT token đầu = token đầu của câu trả lời cuối; backend chỉ stream câu trả lời sau khi vòng lặp agent kết thúc nên giá trị này gần bằng latency tổng. Latency theo bước suy ra từ mốc thời gian của các event `step` (thinking_step = lượt LLM, tool_execution = lượt tool). Chi phí = token x đơn giá ghi trong manifest (`pricing`); N/A nếu manifest không có đơn giá.*

---

# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)

| Tầng nguyên nhân | Số ca lỗi | Tỷ trọng (%) | Ví dụ câu hỏi / Chi tiết |
| :--- | :---: | :---: | :--- |
| Layer 2 (Retrieval) | 20 | 58.8% | A01(retrieval_rank_or_query), A06(retrieval_rank_or_query), A07(retrieval_rank_or_query), A08(retrieval_rank_or_query), B14(retrieval_rank_or_query) |
| Layer 3 (Reasoning/Synthesis) | 10 | 29.4% | A04(other), A35(missing_fact), B09(missing_fact), B15(early_stop), B40(citation_error) |
| Layer 3 (IntentGate) | 2 | 5.9% | D28(gate_error), D47(gate_error) |
| Layer 1 (OCR/Table) | 2 | 5.9% | E48(ocr_missing_text), E52(ocr_missing_text) |
