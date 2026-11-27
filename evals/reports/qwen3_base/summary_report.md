# Báo cáo Tổng hợp Thực nghiệm AI — DATN_N6

- **Run tag:** `qwen3_base` — *Qwen3-14B baseline (clean re-run, 30q x 1)*
- **Dataset version:** `1.0.0` (Công ty Cổ phần Đông Hải Bến Tre)
- **Agent model:** `qwen/qwen3-14b` (`thinking=None`, `temp=0.2`, `max_tokens=2048`) | **Git commit:** `a6e93dd`
- **Framework / Rubric version:** `1.0.0` / `1.0.0` | **Judges:** `openai/gpt-4o-mini`, `google/gemini-2.5-flash`

---

# Bảng 2 — Kết quả Thực nghiệm Chunking & Retrieval

| Mã | Chỉ số | Số đạt / Tổng | Tỷ lệ / Điểm | Wilson 95% CI |
| :--- | :--- | :---: | :---: | :---: |
| CHK-01 | Table Header Repetition | 34/36 | 94.4% | N/A |
| CHK-02 | Provenance & BBox Integrity | 1062/1065 | 99.7% | N/A |
| CHK-03 | Chunk Size & Word Boundary | 1043/1065 | 97.9% | N/A |
| RET-01 | Retrieval Hit@8 (Nhóm A+B) | 2/10 | 20.0% (MRR=0.216) | [5.7%, 51.0%] |
| RET-02 | Retrieval Hit@8 (Nhóm C) | 0/10 | 0.0% (MRR=0.587) | [0.0%, 27.8%] |
| RET-ALL | Retrieval Hit@8 (Tổng hợp) | 2/20 | 10.0% (MRR=0.401) | [2.8%, 30.1%] |

---

# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation

| Nhóm | Lượt | Intent Acc | Tool&Calc Acc | Answer (J1/J5) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 8 | 100.0% | 100.0% | 0.375 | 62.5% | 70.6% | 43.2% | 3.12 | 0.0% | 54508 / 93721 |
| B | 7 | 100.0% | 85.7% | 0.500 | 42.9% | 100.0% | 88.0% | 2.14 | 0.0% | 48120 / 80787 |
| C | 10 | 100.0% | 10.0% | 0.350 | 20.0% | 94.2% | 81.7% | 3.50 | 0.0% | 53266 / 112116 |
| D | 5 | 100.0% | 100.0% | 1.000 | 80.0% | N/A | N/A | 0.80 | 0.0% | 7990 / 28797 |
| ALL | 30 | 100.0% | 66.7% | 0.500 | 46.7% | 87.2% | 70.4% | 2.63 | 0.0% | 50480 / 111373 |

---

# Bảng 3b — Độ ổn định Đa lượt & Độ đồng thuận 2 LLM Judges

| Chỉ số Độ tin cậy / Ổn định | Giá trị |
| :--- | :---: |
| Số câu hỏi duy nhất | 30 |
| Pass@k (ít nhất 1 lượt đạt >= 0.9) | 36.7% |
| Độ lệch chuẩn trung bình giữa các lượt lặp (Std) | 0.0000 |
| Inter-Judge Agreement (Cohen's κ) | 0.3611 |
| Inter-Judge Rank Correlation (Spearman ρ) | 0.3729 |
| Số lượt Judge bất đồng (|diff| > 0.5) | 13 |
| Số lượt xung đột Judge vs. Code NumFactRecall | 1 |
| Tổng số lượt Guardrail Leak (mục tiêu = 0) | 0 |

---

# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)

| Tầng nguyên nhân | Số ca lỗi | Tỷ trọng (%) | Ví dụ câu hỏi / Chi tiết |
| :--- | :---: | :---: | :--- |
| Layer 2 (Retrieval) | 18 | 81.8% | A02(retrieval_rank_or_query), A04(retrieval_rank_or_query), A05(retrieval_rank_or_query), A06(retrieval_rank_or_query), A07(retrieval_rank_or_query) |
| Layer 3 (Reasoning/Synthesis) | 4 | 18.2% | B10(citation_error), B11(citation_error), B12(citation_error), B13(citation_error) |
