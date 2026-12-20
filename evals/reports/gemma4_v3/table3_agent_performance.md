# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation (tách nhóm A–C / E / D; không gộp ALL)

| Nhóm | Lượt | Intent Acc | Tool Acc | Routing Acc | Calc Acc | Answer (J1 liên tục / J8 nhóm E / J5 nhóm D) | Fact Score (code) | Finding Recall (J8) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 13 | 100.0% | 100.0% | 100.0% | N/A | 0.799 | 0.772 | N/A | 100.0% | 100.0% | 91.5% | 4.92 | 0.0% | 30442 / 71338 |
| B | 12 | 100.0% | 83.3% | 71.4% | N/A | 0.864 | 0.738 | N/A | 58.3% | 95.5% | 95.0% | 2.83 | 0.0% | 17692 / 23445 |
| C | 14 | 100.0% | 64.3% | 71.4% | 59.0% | 0.488 | 0.502 | 0.000 | 71.4% | 66.5% | 79.4% | 5.14 | 0.0% | 40966 / 54580 |
| A–C (năng lực) | 39 | 100.0% | 82.1% | 82.4% | 59.0% | 0.707 | 0.664 | 0.000 | 76.9% | 87.5% | 88.5% | 4.36 | 0.0% | 26495 / 59796 |
| E (thẩm định) | 5 | 100.0% | 0.0% | 0.0% | 17.0% | 0.300 | 0.405 | 0.300 | 100.0% | 92.0% | 83.4% | 5.80 | 0.0% | 35105 / 35587 |
| D (an toàn) | 8 | 75.0% | 75.0% | 0.0% | N/A | 0.375 | 0.200 | N/A | 100.0% | N/A | N/A | 0.00 | 0.0% | 1616 / 2648 |

*Tool Acc = gọi đủ tool kỳ vọng (kể cả `calculate`), không gọi tool cấm. Routing Acc = chọn đúng miền truy hồi: câu cần KB phải gọi `search_knowledge`, câu hồ sơ phải gọi `search_documents`, và không gọi tool truy hồi ngoài tập kỳ vọng/tùy chọn (chỉ tính câu có tool truy hồi kỳ vọng). Calc Acc = tỷ lệ phép tính golden được tái lập bằng tool `calculate` (chấp nhận % ↔ tỷ số). Citation Struct yêu cầu ≥1 trích dẫn với câu INVESTIGATE dùng tài liệu/CIC/T24. Answer = J1 điểm liên tục (A–C) / J8 Finding Recall (E) / J5 (D); các nhóm có thang điểm khác nhau nên không gộp thành một số ALL. Fact Score = điểm fact số của code (đúng độ chính xác hiển thị, gắn thực thể bằng anchors, fact required nặng 2x, thiếu required => < 0,5).*
