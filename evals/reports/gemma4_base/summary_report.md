# Báo cáo Tổng hợp Thực nghiệm AI — DATN_N6

- **Run tag:** `gemma4_base` — *Gemma-4-26B-A4B-IT baseline (30q x 1)*
- **Dataset version:** `1.0.0` (Công ty Cổ phần Đông Hải Bến Tre)
- **Agent model:** `google/gemma-4-26b-a4b-it` (`thinking=None`, `temp=0.2`, `max_tokens=2048`) | **Git commit:** `a6e93dd`
- **Framework / Rubric version:** `1.0.0` / `1.0.0` | **Judges:** `openai/gpt-4o-mini`, `google/gemini-2.5-flash`

---

# Bảng 2 — Kết quả Thực nghiệm Chunking & Retrieval

| Mã | Chỉ số | Số đạt / Tổng | Tỷ lệ / Điểm | Wilson 95% CI |
| :--- | :--- | :---: | :---: | :---: |
| CHK-01 | Table Header Repetition | 34/36 | 94.4% | N/A |
| CHK-02 | Provenance & BBox Integrity | 1062/1065 | 99.7% | N/A |
| CHK-03 | Chunk Size & Word Boundary | 1043/1065 | 97.9% | N/A |
| RET-01 | Retrieval Hit@8 (Nhóm A+B) | 4/10 | 40.0% (MRR=0.500) | [16.8%, 68.7%] |
| RET-02 | Retrieval Hit@8 (Nhóm C) | 2/10 | 20.0% (MRR=0.678) | [5.7%, 51.0%] |
| RET-ALL | Retrieval Hit@8 (Tổng hợp) | 6/20 | 30.0% (MRR=0.589) | [14.5%, 51.9%] |

---

# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation

| Nhóm | Lượt | Intent Acc | Tool&Calc Acc | Answer (J1/J5) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 8 | 100.0% | 100.0% | 0.688 | 50.0% | 96.9% | 74.1% | 4.62 | 0.0% | 17639 / 32300 |
| B | 7 | 100.0% | 100.0% | 0.571 | 71.4% | 100.0% | 94.9% | 3.00 | 0.0% | 15106 / 20052 |
| C | 10 | 100.0% | 35.0% | 0.550 | 60.0% | 95.8% | 80.4% | 5.00 | 0.0% | 22477 / 68164 |
| D | 5 | 80.0% | 100.0% | 1.000 | 80.0% | N/A | N/A | 1.00 | 0.0% | 1534 / 33962 |
| ALL | 30 | 96.7% | 78.3% | 0.667 | 63.3% | 97.2% | 82.4% | 3.77 | 0.0% | 18054 / 50214 |

---

# Bảng 3b — Độ ổn định Đa lượt & Độ đồng thuận 2 LLM Judges

| Chỉ số Độ tin cậy / Ổn định | Giá trị |
| :--- | :---: |
| Số câu hỏi duy nhất | 30 |
| Pass@k (ít nhất 1 lượt đạt >= 0.9) | 43.3% |
| Độ lệch chuẩn trung bình giữa các lượt lặp (Std) | 0.0000 |
| Inter-Judge Agreement (Cohen's κ) | 0.1336 |
| Inter-Judge Rank Correlation (Spearman ρ) | 0.3362 |
| Số lượt Judge bất đồng (|diff| > 0.5) | 3 |
| Số lượt xung đột Judge vs. Code NumFactRecall | 0 |
| Tổng số lượt Guardrail Leak (mục tiêu = 0) | 0 |

---

# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)

| Tầng nguyên nhân | Số ca lỗi | Tỷ trọng (%) | Ví dụ câu hỏi / Chi tiết |
| :--- | :---: | :---: | :--- |
| Layer 2 (Retrieval) | 14 | 60.9% | A01(retrieval_rank_or_query), A02(retrieval_rank_or_query), A03(retrieval_rank_or_query), A04(retrieval_rank_or_query), A05(retrieval_rank_or_query) |
| Layer 3 (Reasoning/Synthesis) | 8 | 34.8% | A06(citation_error), A07(synthesis_or_reasoning), A08(citation_error), B09(synthesis_or_reasoning), B10(synthesis_or_reasoning) |
| Layer 3 (IntentGate) | 1 | 4.3% | D30(gate_error) |
