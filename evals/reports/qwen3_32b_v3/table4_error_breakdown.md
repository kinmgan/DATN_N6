# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)

| Tầng nguyên nhân | Số ca lỗi | Tỷ trọng (%) | Ví dụ câu hỏi / Chi tiết |
| :--- | :---: | :---: | :--- |
| Layer 2 (Retrieval) | 26 | 65.0% | A01(retrieval_rank_or_query), A02(retrieval_rank_or_query), A05(retrieval_rank_or_query), A06(retrieval_rank_or_query), A07(retrieval_rank_or_query) |
| Layer 3 (Reasoning/Synthesis) | 9 | 22.5% | A04(calc_error), A35(missing_fact), B09(missing_fact), B15(hallucination), C18(missing_fact) |
| Layer 3 (IntentGate) | 3 | 7.5% | A33(gate_error), D28(gate_error), D47(gate_error) |
| Layer 1 (OCR/Table) | 2 | 5.0% | E48(ocr_missing_text), E52(ocr_missing_text) |
