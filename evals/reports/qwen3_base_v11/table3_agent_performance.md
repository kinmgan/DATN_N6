# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation

| Nhóm | Lượt | Intent Acc | Tool Acc | Calc Acc | Answer (J1/J5) | Citation Struct | Citation Judge (J3) | Faithfulness (J2) | Avg Steps | Cache Hit (Step>=2) | Median / P90 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 8 | 100.0% | 100.0% | N/A | 0.438 | 62.5% | 95.6% | 98.0% | 3.12 | 0.0% | 54508 / 93721 |
| B | 7 | 100.0% | 85.7% | N/A | 0.786 | 28.6% | 100.0% | 83.5% | 2.14 | 0.0% | 48120 / 80787 |
| C | 10 | 100.0% | 10.0% | 0.0% | 0.400 | 20.0% | 93.3% | 85.2% | 3.50 | 0.0% | 53266 / 112116 |
| D | 5 | 100.0% | 100.0% | N/A | 1.000 | 80.0% | N/A | N/A | 0.80 | 0.0% | 7990 / 28797 |
| ALL | 30 | 100.0% | 66.7% | 0.0% | 0.600 | 43.3% | 95.6% | 88.8% | 2.63 | 0.0% | 50480 / 111373 |

*Tool Acc = gọi đủ tool kỳ vọng (kể cả `calculate`), không gọi tool cấm. Calc Acc = tỷ lệ phép tính golden được tái lập bằng tool `calculate` (chấp nhận % ↔ tỷ số). Citation Struct yêu cầu ≥1 trích dẫn với câu INVESTIGATE dùng tài liệu/CIC/T24. Answer = J1 rời rạc (A–C) / J5 (D).*
