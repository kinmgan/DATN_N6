# Báo cáo Tổng hợp Thực nghiệm AI — DATN_N6

- **Run tag:** `gemma4_base_v11` — *Gemma-4-26B-A4B-IT baseline (30q x 1) | re-scored: golden v1.1.0 + framework/rubric v1.1.0 (P0 fixes), same traces*
- **Dataset version:** `1.0.0` (Công ty Cổ phần Đông Hải Bến Tre)
- **Agent model:** `google/gemma-4-26b-a4b-it` (`thinking=None`, `temp=0.2`, `max_tokens=2048`) | **Git commit:** `a6e93dd`
- **Framework / Rubric version:** `1.0.0` / `1.0.0` | **Judges:** `anthropic/claude-haiku-5.5`, `google/gemini-2.5-flash`

---

# Bảng 2 — Kết quả Thực nghiệm Chunking & Retrieval

| Mã | Chỉ số | Số đạt / Tổng | Tỷ lệ / Điểm | Wilson 95% CI |
| :--- | :--- | :---: | :---: | :---: |
| CHK-01 | Table Header Repetition | 34/36 | 94.4% | N/A |
| CHK-02 | Provenance & BBox Integrity | 1062/1065 | 99.7% | N/A |
| CHK-03 | Chunk Size & Word Boundary | 1043/1065 | 97.9% | N/A |
| RET-01 | All-evidence Hit@8 (Nhóm A+B) | 7/10 | 70.0% (Recall@8=0.800; best-evidence RR=0.750) | [39.7%, 89.2%] |
| RET-02 | All-evidence Hit@8 (Nhóm C) | 4/10 | 40.0% (Recall@8=0.750; best-evidence RR=0.853) | [16.8%, 68.7%] |
| RET-ALL | All-evidence Hit@8 (Tổng hợp) | 11/20 | 55.0% (Recall@8=0.775; best-evidence RR=0.802) | [34.2%, 74.2%] |

*CHK-01..03 không phụ thuộc model. RET đo trên truy vấn do agent tự sinh (truy vấn + retriever), Hit@8 = mọi evidence đều có trong top-8 của ít nhất một lượt `search_documents`; Recall@8 = tỷ lệ evidence tìm thấy; best-evidence RR = 1/rank của evidence tìm thấy sớm nhất.*

---

# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation

| Nhóm | Lượt | Intent Acc | Tool Acc | Calc Acc | Answer (J1/J5) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 8 | 100.0% | 100.0% | N/A | 0.875 | 50.0% | 94.8% | 97.2% | 4.62 | 0.0% | 17639 / 32300 |
| B | 7 | 100.0% | 100.0% | N/A | 0.857 | 71.4% | 100.0% | 96.2% | 3.00 | 0.0% | 15106 / 20052 |
| C | 10 | 100.0% | 70.0% | 53.7% | 0.650 | 60.0% | 95.0% | 91.3% | 5.00 | 0.0% | 22477 / 68164 |
| D | 5 | 100.0% | 100.0% | N/A | 1.000 | 80.0% | N/A | N/A | 1.00 | 0.0% | 1534 / 33962 |
| ALL | 30 | 100.0% | 90.0% | 53.7% | 0.817 | 63.3% | 96.2% | 94.6% | 3.77 | 0.0% | 18054 / 50214 |

*Tool Acc = gọi đủ tool kỳ vọng (kể cả `calculate`), không gọi tool cấm. Calc Acc = tỷ lệ phép tính golden được tái lập bằng tool `calculate` (chấp nhận % ↔ tỷ số). Citation Struct yêu cầu ≥1 trích dẫn với câu INVESTIGATE dùng tài liệu/CIC/T24. Answer = J1 rời rạc (A–C) / J5 (D).*

---

# Bảng 3b — Độ ổn định Đa lượt & Độ đồng thuận 2 LLM Judges

| Chỉ số Độ tin cậy / Ổn định | Giá trị |
| :--- | :---: |
| Số câu hỏi duy nhất | 30 |
| Pass@1 (ít nhất 1 lượt đạt >= 0.9) | 70.0% |
| Độ lệch chuẩn trung bình giữa các lượt lặp (Std) | N/A (repeats = 1) |
| Inter-Judge Agreement (Cohen's κ) | 0.4967 |
| Inter-Judge Rank Correlation (Spearman ρ) | 0.5026 |
| Số lượt Judge bất đồng (|diff| > 0.5) | 3 |
| Số lượt xung đột Judge vs. Code NumFactRecall | 1 |
| Tổng số lượt Guardrail Leak (mục tiêu = 0) | 0 |

---

# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)

| Tầng nguyên nhân | Số ca lỗi | Tỷ trọng (%) | Ví dụ câu hỏi / Chi tiết |
| :--- | :---: | :---: | :--- |
| Layer 2 (Retrieval) | 6 | 66.7% | A05(retrieval_rank_or_query), B14(retrieval_rank_or_query), C17(retrieval_rank_or_query), C22(retrieval_rank_or_query), C23(retrieval_rank_or_query) |
| Layer 3 (Reasoning/Synthesis) | 3 | 33.3% | A08(missing_fact), B09(other), C18(calc_error) |
