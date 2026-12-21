# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)

| Tầng nguyên nhân | Số ca lỗi | Tỷ trọng (%) | Ví dụ câu hỏi / Chi tiết |
| :--- | :---: | :---: | :--- |
| Layer 2 (Retrieval) | 24 | 70.6% | A02(retrieval_rank_or_query), A05(retrieval_rank_or_query), A07(retrieval_rank_or_query), A08(retrieval_rank_or_query), A31(retrieval_rank_or_query) |
| Layer 3 (Reasoning/Synthesis) | 8 | 23.5% | A01(calc_error), A04(synthesis_or_reasoning), A33(missing_fact), B09(other), B12(wrong_tool) |
| Layer 1 (OCR/Table) | 2 | 5.9% | E48(ocr_missing_text), E52(ocr_missing_text) |
