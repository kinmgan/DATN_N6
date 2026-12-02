# Bảng 2 — Kết quả Thực nghiệm Chunking & Retrieval

| Mã | Chỉ số | Số đạt / Tổng | Tỷ lệ / Điểm | Wilson 95% CI |
| :--- | :--- | :---: | :---: | :---: |
| CHK-01 | Table Header Repetition | 34/36 | 94.4% | N/A |
| CHK-02 | Provenance & BBox Integrity | 1062/1065 | 99.7% | N/A |
| CHK-03 | Chunk Size & Word Boundary | 1043/1065 | 97.9% | N/A |
| RET-01 | All-evidence Hit@8 (Nhóm A+B) | 13/20 | 65.0% (Recall@8=0.675; best-evidence RR=0.650) | [43.3%, 81.9%] |
| RET-02 | All-evidence Hit@8 (Nhóm C) | 4/14 | 28.6% (Recall@8=0.607; best-evidence RR=0.641) | [11.7%, 54.6%] |
| RET-02E | All-evidence Hit@8 (Nhóm E - thẩm định) | 1/5 | 20.0% (Recall@8=0.460; best-evidence RR=0.600) | [3.6%, 62.5%] |
| RET-ALL | All-evidence Hit@8 (Tổng hợp) | 18/39 | 46.2% (Recall@8=0.623; best-evidence RR=0.640) | [31.6%, 61.4%] |
| RET-WS | Recall@8 evidence hồ sơ (`search_documents`) | 15/33 | Recall@8=0.639 | N/A |
| RET-KB | Recall@8 evidence KB (`search_knowledge`) | 7/16 | Recall@8=0.438 | N/A |

*CHK-01..03 không phụ thuộc model. RET đo trên truy vấn do agent tự sinh (truy vấn + retriever), Hit@8 = mọi evidence đều có trong top-8 của ít nhất một lượt gọi tool ĐÚNG MIỀN (evidence hồ sơ <- `search_documents`, evidence KB <- `search_knowledge`); Recall@8 = tỷ lệ evidence tìm thấy (RET-WS / RET-KB tách theo miền; số đạt/tổng của hai dòng này đếm câu có recall = 1); best-evidence RR = 1/rank của evidence tìm thấy sớm nhất.*
