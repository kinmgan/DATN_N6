# Bảng 2 — Kết quả Thực nghiệm Chunking & Retrieval

| Mã | Chỉ số | Số đạt / Tổng | Tỷ lệ / Điểm | Wilson 95% CI |
| :--- | :--- | :---: | :---: | :---: |
| CHK-01 | Table Header Repetition | 34/36 | 94.4% | N/A |
| CHK-02 | Provenance & BBox Integrity | 1062/1065 | 99.7% | N/A |
| CHK-03 | Chunk Size & Word Boundary | 1043/1065 | 97.9% | N/A |
| RET-01 | All-evidence Hit@8 (Nhóm A+B) | 17/20 | 85.0% (Recall@8=0.900; best-evidence RR=0.875) | [64.0%, 94.8%] |
| RET-02 | All-evidence Hit@8 (Nhóm C) | 4/14 | 28.6% (Recall@8=0.667; best-evidence RR=0.881) | [11.7%, 54.6%] |
| RET-02E | All-evidence Hit@8 (Nhóm E - thẩm định) | 1/5 | 20.0% (Recall@8=0.600; best-evidence RR=0.867) | [3.6%, 62.5%] |
| RET-ALL | All-evidence Hit@8 (Tổng hợp) | 22/39 | 56.4% (Recall@8=0.778; best-evidence RR=0.876) | [41.0%, 70.7%] |
| RET-WS | Recall@8 evidence hồ sơ (`search_documents`) | 18/33 | Recall@8=0.767 | N/A |
| RET-KB | Recall@8 evidence KB (`search_knowledge`) | 9/16 | Recall@8=0.625 | N/A |

*CHK-01..03 không phụ thuộc model. RET đo trên truy vấn do agent tự sinh (truy vấn + retriever), Hit@8 = mọi evidence đều có trong top-8 của ít nhất một lượt gọi tool ĐÚNG MIỀN (evidence hồ sơ <- `search_documents`, evidence KB <- `search_knowledge`); Recall@8 = tỷ lệ evidence tìm thấy (RET-WS / RET-KB tách theo miền; số đạt/tổng của hai dòng này đếm câu có recall = 1); best-evidence RR = 1/rank của evidence tìm thấy sớm nhất.*
