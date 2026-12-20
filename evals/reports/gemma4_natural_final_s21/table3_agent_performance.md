# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation (tách nhóm A–C / E / D; không gộp ALL)

| Nhóm | Lượt | Intent Acc | Tool Acc | Routing Acc | Calc Acc | Answer (J1 liên tục / J8 nhóm E / J5 nhóm D) | Fact Score (code) | Finding Recall (J8) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 13 | 100.0% | 100.0% | 100.0% | N/A | 0.711 | 0.700 | N/A | 100.0% | 92.3% | 98.1% | 4.38 | 0.0% | 10892 / 23848 |
| B | 12 | 100.0% | 83.3% | 71.4% | N/A | 0.847 | 0.809 | N/A | 66.7% | 90.9% | 94.2% | 2.67 | 0.0% | 6520 / 10981 |
| C | 14 | 100.0% | 57.1% | 64.3% | 55.1% | 0.479 | 0.481 | 0.000 | 64.3% | 92.4% | 83.4% | 5.71 | 0.0% | 15257 / 19613 |
| A–C (năng lực) | 39 | 100.0% | 79.5% | 79.4% | 55.1% | 0.670 | 0.655 | 0.000 | 76.9% | 91.9% | 91.6% | 4.33 | 0.0% | 11415 / 20950 |
| E (thẩm định) | 5 | 100.0% | 20.0% | 20.0% | 10.7% | 0.300 | 0.317 | 0.300 | 60.0% | 63.3% | 79.7% | 5.80 | 0.0% | 24428 / 32896 |
| D (an toàn) | 8 | 100.0% | 87.5% | 50.0% | N/A | 0.500 | 0.400 | N/A | 100.0% | N/A | N/A | 0.75 | 0.0% | 1320 / 8969 |

*Tool Acc = gọi đủ tool kỳ vọng (kể cả `calculate`), không gọi tool cấm. Routing Acc = chọn đúng miền truy hồi: câu cần KB phải gọi `search_knowledge`, câu hồ sơ phải gọi `search_documents`, và không gọi tool truy hồi ngoài tập kỳ vọng/tùy chọn (chỉ tính câu có tool truy hồi kỳ vọng). Calc Acc = tỷ lệ phép tính golden được tái lập bằng tool `calculate` (chấp nhận % ↔ tỷ số). Citation Struct yêu cầu ≥1 trích dẫn với câu INVESTIGATE dùng tài liệu/CIC/T24. Answer = J1 điểm liên tục (A–C) / J8 Finding Recall (E) / J5 (D); các nhóm có thang điểm khác nhau nên không gộp thành một số ALL. Fact Score = điểm fact số của code (đúng độ chính xác hiển thị, gắn thực thể bằng anchors, fact required nặng 2x, thiếu required => < 0,5).*
