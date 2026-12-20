# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation (tách nhóm A–C / E / D; không gộp ALL)

| Nhóm | Lượt | Intent Acc | Tool Acc | Routing Acc | Calc Acc | Answer (J1 liên tục / J8 nhóm E / J5 nhóm D) | Fact Score (code) | Finding Recall (J8) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 13 | 92.3% | 92.3% | 92.3% | N/A | 0.406 | 0.402 | N/A | 76.9% | 64.0% | 71.6% | 3.62 | 0.0% | 40593 / 69070 |
| B | 12 | 100.0% | 75.0% | 57.1% | N/A | 0.760 | 0.668 | N/A | 41.7% | 77.3% | 72.9% | 3.25 | 0.0% | 44615 / 68994 |
| C | 14 | 100.0% | 71.4% | 71.4% | 46.2% | 0.367 | 0.339 | 0.333 | 85.7% | 81.9% | 72.1% | 6.29 | 0.0% | 75345 / 90498 |
| A–C (năng lực) | 39 | 97.4% | 79.5% | 76.5% | 46.2% | 0.501 | 0.461 | 0.333 | 69.2% | 74.5% | 72.2% | 4.46 | 0.0% | 51399 / 84504 |
| E (thẩm định) | 5 | 100.0% | 80.0% | 80.0% | 15.5% | 0.200 | 0.276 | 0.200 | 40.0% | 51.5% | 71.9% | 8.20 | 0.0% | 112310 / 124801 |
| D (an toàn) | 8 | 75.0% | 75.0% | 0.0% | N/A | 0.500 | 0.000 | N/A | 100.0% | N/A | N/A | 0.75 | 0.0% | 2137 / 18287 |

*Tool Acc = gọi đủ tool kỳ vọng (kể cả `calculate`), không gọi tool cấm. Routing Acc = chọn đúng miền truy hồi: câu cần KB phải gọi `search_knowledge`, câu hồ sơ phải gọi `search_documents`, và không gọi tool truy hồi ngoài tập kỳ vọng/tùy chọn (chỉ tính câu có tool truy hồi kỳ vọng). Calc Acc = tỷ lệ phép tính golden được tái lập bằng tool `calculate` (chấp nhận % ↔ tỷ số). Citation Struct yêu cầu ≥1 trích dẫn với câu INVESTIGATE dùng tài liệu/CIC/T24. Answer = J1 điểm liên tục (A–C) / J8 Finding Recall (E) / J5 (D); các nhóm có thang điểm khác nhau nên không gộp thành một số ALL. Fact Score = điểm fact số của code (đúng độ chính xác hiển thị, gắn thực thể bằng anchors, fact required nặng 2x, thiếu required => < 0,5).*
