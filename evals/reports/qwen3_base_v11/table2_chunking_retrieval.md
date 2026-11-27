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
