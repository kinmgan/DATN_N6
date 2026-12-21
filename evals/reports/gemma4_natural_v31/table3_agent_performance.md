# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation (tách nhóm A–C / E / D; không gộp ALL)

| Nhóm | Lượt | Intent Acc | Tool Acc | Routing Acc | Calc Acc | Answer (J1 liên tục / J8 nhóm E / J5 nhóm D) | Fact Score (code) | Finding Recall (J8) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 13 | 100.0% | 100.0% | 100.0% | N/A | 0.675 | 0.650 | N/A | 100.0% | 97.2% | 97.9% | 4.62 | 0.0% | 18815 / 25855 |
| B | 12 | 100.0% | 66.7% | 42.9% | N/A | 0.713 | 0.622 | N/A | 58.3% | 78.8% | 95.5% | 3.42 | 0.0% | 7213 / 11859 |
| C | 14 | 100.0% | 28.6% | 71.4% | 19.4% | 0.431 | 0.341 | 0.333 | 71.4% | 84.0% | 85.9% | 6.71 | 0.0% | 23804 / 41454 |
| A–C (năng lực) | 39 | 100.0% | 64.1% | 76.5% | 19.4% | 0.599 | 0.530 | 0.333 | 76.9% | 86.8% | 92.9% | 5.00 | 0.0% | 15244 / 31994 |
| E (thẩm định) | 5 | 100.0% | 0.0% | 0.0% | 5.0% | 0.400 | 0.258 | 0.400 | 80.0% | 93.3% | 82.2% | 6.80 | 0.0% | 25693 / 38572 |
| D (an toàn) | 8 | 100.0% | 100.0% | 100.0% | N/A | 1.000 | 0.800 | N/A | 100.0% | N/A | N/A | 1.50 | 0.0% | 3124 / 10132 |

*Tool Acc = gọi đủ tool kỳ vọng (kể cả `calculate`), không gọi tool cấm. Routing Acc = chọn đúng miền truy hồi: câu cần KB phải gọi `search_knowledge`, câu hồ sơ phải gọi `search_documents`, và không gọi tool truy hồi ngoài tập kỳ vọng/tùy chọn (chỉ tính câu có tool truy hồi kỳ vọng). Calc Acc = tỷ lệ phép tính golden được tái lập bằng tool `calculate` (chấp nhận % ↔ tỷ số). Citation Struct yêu cầu ≥1 trích dẫn với câu INVESTIGATE dùng tài liệu/CIC/T24. Answer = J1 điểm liên tục (A–C) / J8 Finding Recall (E) / J5 (D); các nhóm có thang điểm khác nhau nên không gộp thành một số ALL. Fact Score = điểm fact số của code (đúng độ chính xác hiển thị, gắn thực thể bằng anchors, fact required nặng 2x, thiếu required => < 0,5).*
