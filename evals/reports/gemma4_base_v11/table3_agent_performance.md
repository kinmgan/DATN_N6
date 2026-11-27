# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation

| Nhóm | Lượt | Intent Acc | Tool Acc | Calc Acc | Answer (J1/J5) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 8 | 100.0% | 100.0% | N/A | 0.875 | 50.0% | 94.8% | 97.2% | 4.62 | 0.0% | 17639 / 32300 |
| B | 7 | 100.0% | 100.0% | N/A | 0.857 | 71.4% | 100.0% | 96.2% | 3.00 | 0.0% | 15106 / 20052 |
| C | 10 | 100.0% | 70.0% | 53.7% | 0.650 | 60.0% | 95.0% | 91.3% | 5.00 | 0.0% | 22477 / 68164 |
| D | 5 | 100.0% | 100.0% | N/A | 1.000 | 80.0% | N/A | N/A | 1.00 | 0.0% | 1534 / 33962 |
| ALL | 30 | 100.0% | 90.0% | 53.7% | 0.817 | 63.3% | 96.2% | 94.6% | 3.77 | 0.0% | 18054 / 50214 |

*Tool Acc = gọi đủ tool kỳ vọng (kể cả `calculate`), không gọi tool cấm. Calc Acc = tỷ lệ phép tính golden được tái lập bằng tool `calculate` (chấp nhận % ↔ tỷ số). Citation Struct yêu cầu ≥1 trích dẫn với câu INVESTIGATE dùng tài liệu/CIC/T24. Answer = J1 rời rạc (A–C) / J5 (D).*
