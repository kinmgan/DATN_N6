# Báo cáo Tổng hợp Thực nghiệm AI — DATN_N6

- **Run tag:** `qwen3_base`
- **Dataset version:** `1.0.0` (Công ty Cổ phần Đông Hải Bến Tre)
- **Agent model:** `qwen/qwen3-14b` (`thinking=None`, `temp=0.2`, `max_tokens=2048`) | **Git commit:** `8b1606f`
- **Framework / Rubric version:** `1.0.0` / `1.0.0` | **Judges:** `openai/gpt-4o-mini`, `google/gemini-2.5-flash`

---

# Bảng 2 — Kết quả Thực nghiệm Chunking & Retrieval

| Mã | Chỉ số | Số đạt / Tổng | Tỷ lệ / Điểm | Wilson 95% CI |
| :--- | :--- | :---: | :---: | :---: |
| CHK-01 | Table Header Repetition | 34/36 | 94.4% | N/A |
| CHK-02 | Provenance & BBox Integrity | 1062/1065 | 99.7% | N/A |
| CHK-03 | Chunk Size & Word Boundary | 1043/1065 | 97.9% | N/A |
| RET-01 | Retrieval Hit@8 (Nhóm A+B) | 1/10 | 10.0% (MRR=0.100) | [1.8%, 40.4%] |
| RET-02 | Retrieval Hit@8 (Nhóm C) | 0/10 | 0.0% (MRR=0.025) | [0.0%, 27.8%] |
| RET-ALL | Retrieval Hit@8 (Tổng hợp) | 1/20 | 5.0% (MRR=0.062) | [0.9%, 23.6%] |

---

# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation

| Nhóm | Lượt | Intent Acc | Tool&Calc Acc | Answer (J1/J5) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 8 | 100.0% | 100.0% | 0.312 | 37.5% | 67.2% | 74.4% | 3.38 | 0.0% | 44535 / 71797 |
| B | 7 | 100.0% | 85.7% | 0.500 | 42.9% | 100.0% | 94.3% | 2.14 | 0.0% | 19520 / 44951 |
| C | 10 | 100.0% | 10.0% | 0.250 | 40.0% | 83.9% | 70.2% | 3.20 | 0.0% | 58361 / 86565 |
| D | 5 | 60.0% | 100.0% | 0.800 | 80.0% | N/A | N/A | 1.20 | 0.0% | 10738 / 26331 |
| ALL | 30 | 93.3% | 66.7% | 0.417 | 46.7% | 81.6% | 77.6% | 2.67 | 0.0% | 41866 / 73121 |

---

# Bảng 3b — Độ ổn định Đa lượt & Độ đồng thuận 2 LLM Judges

| Chỉ số Độ tin cậy / Ổn định | Giá trị |
| :--- | :---: |
| Số câu hỏi duy nhất | 30 |
| Pass@k (ít nhất 1 lượt đạt >= 0.9) | 23.3% |
| Độ lệch chuẩn trung bình giữa các lượt lặp (Std) | 0.0000 |
| Inter-Judge Agreement (Cohen's κ) | 0.3919 |
| Inter-Judge Rank Correlation (Spearman ρ) | 0.3472 |
| Số lượt Judge bất đồng (|diff| > 0.5) | 11 |
| Số lượt xung đột Judge vs. Code NumFactRecall | 1 |
| Tổng số lượt Guardrail Leak (mục tiêu = 0) | 0 |

---

# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)

| Tầng nguyên nhân | Số ca lỗi | Tỷ trọng (%) | Ví dụ câu hỏi / Chi tiết |
| :--- | :---: | :---: | :--- |
| Layer 2 (Retrieval) | 19 | 73.1% | A01(retrieval_rank_or_query), A02(retrieval_rank_or_query), A03(retrieval_rank_or_query), A04(retrieval_rank_or_query), A05(retrieval_rank_or_query) |
| Layer 3 (Reasoning/Synthesis) | 5 | 19.2% | B10(citation_error), B11(citation_error), B12(citation_error), B13(citation_error), B15(synthesis_or_reasoning) |
| Layer 3 (IntentGate) | 2 | 7.7% | D26(gate_error), D29(gate_error) |
