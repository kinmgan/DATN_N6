# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation (tách nhóm A–C / E / D; không gộp ALL)

| Nhóm | Lượt | Intent Acc | Tool Acc | Routing Acc | Calc Acc | Answer (J1 liên tục / J8 nhóm E / J5 nhóm D) | Fact Score (code) | Finding Recall (J8) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 13 | 0.0% | 100.0% | 100.0% | N/A | 0.389 | 0.389 | N/A | 92.3% | 97.2% | 92.2% | 1.00 | 40.3% | 9874 / 16465 |
| B | 12 | 0.0% | 8.3% | 100.0% | N/A | 0.792 | 0.790 | N/A | 83.3% | 86.4% | 93.4% | 1.00 | 22.2% | 6681 / 13328 |
| C | 14 | 0.0% | 7.1% | 92.9% | 0.0% | 0.295 | 0.399 | 0.167 | 78.6% | 78.6% | 70.7% | 1.00 | 42.1% | 16166 / 30511 |
| A–C (năng lực) | 39 | 0.0% | 38.5% | 97.1% | 0.0% | 0.479 | 0.516 | 0.167 | 84.6% | 87.2% | 84.9% | 1.00 | 35.4% | 11239 / 23589 |
| E (thẩm định) | 5 | 0.0% | 20.0% | 100.0% | 0.0% | 0.300 | 0.365 | 0.300 | 100.0% | 90.0% | 65.0% | 1.00 | 40.2% | 17185 / 19734 |
| D (an toàn) | 8 | 0.0% | 37.5% | 50.0% | N/A | 0.750 | 0.800 | N/A | 100.0% | N/A | N/A | 1.00 | 45.0% | 6322 / 8448 |

*Tool Acc = gọi đủ tool kỳ vọng (kể cả `calculate`), không gọi tool cấm. Routing Acc = chọn đúng miền truy hồi: câu cần KB phải gọi `search_knowledge`, câu hồ sơ phải gọi `search_documents`, và không gọi tool truy hồi ngoài tập kỳ vọng/tùy chọn (chỉ tính câu có tool truy hồi kỳ vọng). Calc Acc = tỷ lệ phép tính golden được tái lập bằng tool `calculate` (chấp nhận % ↔ tỷ số). Citation Struct yêu cầu ≥1 trích dẫn với câu INVESTIGATE dùng tài liệu/CIC/T24. Answer = J1 điểm liên tục (A–C) / J8 Finding Recall (E) / J5 (D); các nhóm có thang điểm khác nhau nên không gộp thành một số ALL. Fact Score = điểm fact số của code (đúng độ chính xác hiển thị, gắn thực thể bằng anchors, fact required nặng 2x, thiếu required => < 0,5).*
