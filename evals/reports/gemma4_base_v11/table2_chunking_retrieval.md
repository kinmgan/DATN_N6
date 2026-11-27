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
