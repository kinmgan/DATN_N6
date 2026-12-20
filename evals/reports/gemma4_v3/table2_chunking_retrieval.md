# Bảng 2 — Kết quả Thực nghiệm Chunking & Retrieval

| Mã | Chỉ số | Số đạt / Tổng | Tỷ lệ / Điểm | Wilson 95% CI |
| :--- | :--- | :---: | :---: | :---: |
| CHK-01 | Table Header Repetition | 34/36 | 94.4% | N/A |
| CHK-02 | Provenance & BBox Integrity | 1062/1065 | 99.7% | N/A |
| CHK-03 | Chunk Size & Word Boundary | 1043/1065 | 97.9% | N/A |
| RET-01 | All-evidence Hit@8 (Nhóm A+B) | 12/20 | 60.0% (Recall@8=0.625; best-evidence RR=0.510) | [38.7%, 78.1%] |
| RET-02 | All-evidence Hit@8 (Nhóm C) | 2/14 | 14.3% (Recall@8=0.436; best-evidence RR=0.542) | [4.0%, 39.9%] |
| RET-02E | All-evidence Hit@8 (Nhóm E - thẩm định) | 0/5 | 0.0% (Recall@8=0.257; best-evidence RR=0.767) | [0.0%, 43.5%] |
| RET-ALL | All-evidence Hit@8 (Tổng hợp) | 14/39 | 35.9% (Recall@8=0.510; best-evidence RR=0.554) | [22.7%, 51.6%] |
| RET-WS | Recall@8 evidence hồ sơ (`search_documents`) | 11/33 | Recall@8=0.545 | N/A |
| RET-KB | Recall@8 evidence KB (`search_knowledge`) | 4/16 | Recall@8=0.250 | N/A |

*CHK-01..03 không phụ thuộc model. RET đo trên truy vấn do agent tự sinh (truy vấn + retriever), Hit@8 = mọi evidence đều có trong top-8 của ít nhất một lượt gọi tool ĐÚNG MIỀN (evidence hồ sơ <- `search_documents`, evidence KB <- `search_knowledge`); Recall@8 = tỷ lệ evidence tìm thấy (RET-WS / RET-KB tách theo miền; số đạt/tổng của hai dòng này đếm câu có recall = 1); best-evidence RR = 1/rank của evidence tìm thấy sớm nhất.*
