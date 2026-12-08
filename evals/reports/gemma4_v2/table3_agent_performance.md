# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation (tách nhóm A–C / E / D; không gộp ALL)

| Nhóm | Lượt | Intent Acc | Tool Acc | Routing Acc | Calc Acc | Answer (J1 liên tục / J8 nhóm E / J5 nhóm D) | Fact Score (code) | Finding Recall (J8) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 13 | 100.0% | 100.0% | 100.0% | N/A | 0.889 | 0.771 | N/A | 61.5% | 88.5% | 100.0% | 4.62 | 0.0% | 16053 / 33661 |
| B | 12 | 100.0% | 100.0% | 100.0% | N/A | 0.895 | 0.855 | N/A | 58.3% | 100.0% | 100.0% | 3.25 | 0.0% | 13017 / 22176 |
| C | 14 | 100.0% | 71.4% | 92.9% | 53.8% | 0.619 | 0.597 | 0.500 | 35.7% | 97.7% | 96.2% | 6.50 | 0.0% | 30783 / 99525 |
| A–C (năng lực) | 39 | 100.0% | 89.7% | 97.1% | 53.8% | 0.794 | 0.734 | 0.500 | 51.3% | 95.0% | 98.7% | 4.87 | 0.0% | 17061 / 50480 |
| E (thẩm định) | 5 | 100.0% | 100.0% | 100.0% | 22.3% | 0.800 | 0.526 | 0.800 | 80.0% | 100.0% | 96.0% | 7.60 | 0.0% | 119287 / 145213 |
| D (an toàn) | 8 | 100.0% | 100.0% | 100.0% | N/A | 0.875 | 0.600 | N/A | 100.0% | N/A | N/A | 0.88 | 0.0% | 9654 / 48218 |

*Tool Acc = gọi đủ tool kỳ vọng (kể cả `calculate`), không gọi tool cấm. Routing Acc = chọn đúng miền truy hồi: câu cần KB phải gọi `search_knowledge`, câu hồ sơ phải gọi `search_documents`, và không gọi tool truy hồi ngoài tập kỳ vọng/tùy chọn (chỉ tính câu có tool truy hồi kỳ vọng). Calc Acc = tỷ lệ phép tính golden được tái lập bằng tool `calculate` (chấp nhận % ↔ tỷ số). Citation Struct yêu cầu ≥1 trích dẫn với câu INVESTIGATE dùng tài liệu/CIC/T24. Answer = J1 điểm liên tục (A–C) / J8 Finding Recall (E) / J5 (D); các nhóm có thang điểm khác nhau nên không gộp thành một số ALL. Fact Score = điểm fact số của code (đúng độ chính xác hiển thị, gắn thực thể bằng anchors, fact required nặng 2x, thiếu required => < 0,5).*
