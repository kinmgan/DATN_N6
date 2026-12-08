# Bảng 3c — Latency theo bước, TTFT thật và chi phí

| Nhóm | Lượt | Median tổng (ms) | Median gate (ms) | Median LLM (ms) | Median tool (ms) | Median stream cuối (ms) | TTFT event đầu (ms) | TTFT token đầu câu trả lời (ms) | Chi phí TB (USD/lượt) | Tổng chi phí (USD) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A–C | 39 | 17061 | 978 | 12340 | 2626 | 90 | 53 | 17676 | 0.00676 | 0.2637 |
| E | 5 | 119287 | 1790 | 40806 | 44501 | 2152 | 1587 | 118056 | 0.01383 | 0.0692 |
| D | 8 | 9654 | 3615 | 0 | 0 | 1161 | 1507 | 6550 | 0.00131 | 0.0104 |

*TTFT event đầu = sự kiện SSE đầu tiên (turn_started). TTFT token đầu = token đầu của câu trả lời cuối; backend chỉ stream câu trả lời sau khi vòng lặp agent kết thúc nên giá trị này gần bằng latency tổng. Latency theo bước suy ra từ mốc thời gian của các event `step` (thinking_step = lượt LLM, tool_execution = lượt tool). Chi phí = token x đơn giá ghi trong manifest (`pricing`); N/A nếu manifest không có đơn giá.*
