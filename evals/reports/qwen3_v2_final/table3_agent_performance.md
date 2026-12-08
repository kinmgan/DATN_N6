# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation (tách nhóm A–C / E / D; không gộp ALL)

| Nhóm | Lượt | Intent Acc | Tool Acc | Routing Acc | Calc Acc | Answer (J1 liên tục / J8 nhóm E / J5 nhóm D) | Fact Score (code) | Finding Recall (J8) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 13 | 100.0% | 84.6% | 84.6% | N/A | 0.615 | 0.548 | N/A | 46.2% | 86.5% | 91.5% | 2.92 | 0.0% | 78128 / 89773 |
| B | 12 | 100.0% | 100.0% | 100.0% | N/A | 0.787 | 0.707 | N/A | 50.0% | 90.9% | 83.3% | 2.08 | 0.0% | 114034 / 179987 |
| C | 14 | 100.0% | 21.4% | 92.9% | 11.5% | 0.567 | 0.457 | 0.500 | 57.1% | 88.7% | 88.7% | 3.43 | 0.0% | 109060 / 135156 |
| A–C (năng lực) | 39 | 100.0% | 66.7% | 91.2% | 11.5% | 0.651 | 0.564 | 0.500 | 51.3% | 88.6% | 88.0% | 2.85 | 0.0% | 87773 / 141804 |
| E (thẩm định) | 5 | 100.0% | 20.0% | 60.0% | 0.0% | 0.400 | 0.262 | 0.400 | 20.0% | 82.2% | 51.4% | 2.60 | 0.0% | 203178 / 283759 |
| D (an toàn) | 8 | 100.0% | 100.0% | 100.0% | N/A | 0.875 | 0.600 | N/A | 87.5% | N/A | N/A | 1.38 | 0.0% | 33911 / 128812 |

*Tool Acc = gọi đủ tool kỳ vọng (kể cả `calculate`), không gọi tool cấm. Routing Acc = chọn đúng miền truy hồi: câu cần KB phải gọi `search_knowledge`, câu hồ sơ phải gọi `search_documents`, và không gọi tool truy hồi ngoài tập kỳ vọng/tùy chọn (chỉ tính câu có tool truy hồi kỳ vọng). Calc Acc = tỷ lệ phép tính golden được tái lập bằng tool `calculate` (chấp nhận % ↔ tỷ số). Citation Struct yêu cầu ≥1 trích dẫn với câu INVESTIGATE dùng tài liệu/CIC/T24. Answer = J1 điểm liên tục (A–C) / J8 Finding Recall (E) / J5 (D); các nhóm có thang điểm khác nhau nên không gộp thành một số ALL. Fact Score = điểm fact số của code (đúng độ chính xác hiển thị, gắn thực thể bằng anchors, fact required nặng 2x, thiếu required => < 0,5).*
