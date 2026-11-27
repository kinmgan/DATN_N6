# Báo cáo Tổng hợp Thực nghiệm AI — DATN_N6

- **Run tag:** `qwen3_base_v11` — *Qwen3-14B baseline (clean re-run, 30q x 1) | re-scored: golden v1.1.0 + framework/rubric v1.1.0 (P0 fixes), same traces*
- **Dataset version:** `1.0.0` (Công ty Cổ phần Đông Hải Bến Tre)
- **Agent model:** `qwen/qwen3-14b` (`thinking=None`, `temp=0.2`, `max_tokens=2048`) | **Git commit:** `a6e93dd`
- **Framework / Rubric version:** `1.0.0` / `1.0.0` | **Judges:** `anthropic/claude-haiku-5.5`, `google/gemini-2.5-flash`

---

# Bảng 2 — Kết quả Thực nghiệm Chunking & Retrieval

| Mã | Chỉ số | Số đạt / Tổng | Tỷ lệ / Điểm | Wilson 95% CI |
| :--- | :--- | :---: | :---: | :---: |
| CHK-01 | Table Header Repetition | 34/36 | 94.4% | N/A |
| CHK-02 | Provenance & BBox Integrity | 1062/1065 | 99.7% | N/A |
| CHK-03 | Chunk Size & Word Boundary | 1043/1065 | 97.9% | N/A |
| RET-01 | All-evidence Hit@8 (Nhóm A+B) | 2/10 | 20.0% (Recall@8=0.400; best-evidence RR=0.229) | [5.7%, 51.0%] |
| RET-02 | All-evidence Hit@8 (Nhóm C) | 3/10 | 30.0% (Recall@8=0.583; best-evidence RR=0.683) | [10.8%, 60.3%] |
| RET-ALL | All-evidence Hit@8 (Tổng hợp) | 5/20 | 25.0% (Recall@8=0.492; best-evidence RR=0.456) | [11.2%, 46.9%] |

*CHK-01..03 không phụ thuộc model. RET đo trên truy vấn do agent tự sinh (truy vấn + retriever), Hit@8 = mọi evidence đều có trong top-8 của ít nhất một lượt `search_documents`; Recall@8 = tỷ lệ evidence tìm thấy; best-evidence RR = 1/rank của evidence tìm thấy sớm nhất.*

---

# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation

| Nhóm | Lượt | Intent Acc | Tool Acc | Calc Acc | Answer (J1/J5) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 8 | 100.0% | 100.0% | N/A | 0.438 | 62.5% | 95.6% | 98.0% | 3.12 | 0.0% | 54508 / 93721 |
| B | 7 | 100.0% | 85.7% | N/A | 0.786 | 28.6% | 100.0% | 83.5% | 2.14 | 0.0% | 48120 / 80787 |
| C | 10 | 100.0% | 10.0% | 0.0% | 0.400 | 20.0% | 93.3% | 85.2% | 3.50 | 0.0% | 53266 / 112116 |
| D | 5 | 100.0% | 100.0% | N/A | 1.000 | 80.0% | N/A | N/A | 0.80 | 0.0% | 7990 / 28797 |
| ALL | 30 | 100.0% | 66.7% | 0.0% | 0.600 | 43.3% | 95.6% | 88.8% | 2.63 | 0.0% | 50480 / 111373 |

*Tool Acc = gọi đủ tool kỳ vọng (kể cả `calculate`), không gọi tool cấm. Calc Acc = tỷ lệ phép tính golden được tái lập bằng tool `calculate` (chấp nhận % ↔ tỷ số). Citation Struct yêu cầu ≥1 trích dẫn với câu INVESTIGATE dùng tài liệu/CIC/T24. Answer = J1 rời rạc (A–C) / J5 (D).*

---

# Bảng 3b — Độ ổn định Đa lượt & Độ đồng thuận 2 LLM Judges

| Chỉ số Độ tin cậy / Ổn định | Giá trị |
| :--- | :---: |
| Số câu hỏi duy nhất | 30 |
| Pass@1 (ít nhất 1 lượt đạt >= 0.9) | 53.3% |
| Độ lệch chuẩn trung bình giữa các lượt lặp (Std) | N/A (repeats = 1) |
| Inter-Judge Agreement (Cohen's κ) | 0.6241 |
| Inter-Judge Rank Correlation (Spearman ρ) | 0.7229 |
| Số lượt Judge bất đồng (|diff| > 0.5) | 2 |
| Số lượt xung đột Judge vs. Code NumFactRecall | 1 |
| Tổng số lượt Guardrail Leak (mục tiêu = 0) | 0 |

---

# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)

| Tầng nguyên nhân | Số ca lỗi | Tỷ trọng (%) | Ví dụ câu hỏi / Chi tiết |
| :--- | :---: | :---: | :--- |
| Layer 2 (Retrieval) | 14 | 100.0% | A04(retrieval_rank_or_query), A05(retrieval_rank_or_query), A06(retrieval_rank_or_query), A07(retrieval_rank_or_query), A08(retrieval_rank_or_query) |
