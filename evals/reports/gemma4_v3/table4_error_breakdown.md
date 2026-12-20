# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)

| Tầng nguyên nhân | Số ca lỗi | Tỷ trọng (%) | Ví dụ câu hỏi / Chi tiết |
| :--- | :---: | :---: | :--- |
| Layer 2 (Retrieval) | 20 | 58.8% | A01(retrieval_rank_or_query), A06(retrieval_rank_or_query), A07(retrieval_rank_or_query), A08(retrieval_rank_or_query), B14(retrieval_rank_or_query) |
| Layer 3 (Reasoning/Synthesis) | 10 | 29.4% | A04(other), A35(missing_fact), B09(missing_fact), B15(early_stop), B40(citation_error) |
| Layer 3 (IntentGate) | 2 | 5.9% | D28(gate_error), D47(gate_error) |
| Layer 1 (OCR/Table) | 2 | 5.9% | E48(ocr_missing_text), E52(ocr_missing_text) |
