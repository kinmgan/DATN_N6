# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)

| Tầng nguyên nhân | Số ca lỗi | Tỷ trọng (%) | Ví dụ câu hỏi / Chi tiết |
| :--- | :---: | :---: | :--- |
| Layer 2 (Retrieval) | 23 | 65.7% | A01(retrieval_rank_or_query), A05(retrieval_rank_or_query), A06(retrieval_rank_or_query), A07(retrieval_rank_or_query), A08(retrieval_rank_or_query) |
| Layer 3 (Reasoning/Synthesis) | 10 | 28.6% | B09(other), B15(early_stop), B36(missing_fact), C18(missing_fact), C42(missing_fact) |
| Layer 1 (OCR/Table) | 2 | 5.7% | E48(ocr_missing_text), E52(ocr_missing_text) |
