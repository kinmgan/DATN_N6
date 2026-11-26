# Rubric J6 — Retrieval Relevance Fallback (v1.0.0)

Bạn là giám khảo đánh giá chất lượng truy hồi (Retrieval Relevance).
Nhiệm vụ: Với danh sách Top-K chunks truy hồi được cho `QUESTION` và `GOLD_FACTS`, gán nhãn độ liên quan cho từng chunk và xác định xem tập chunk có chứa đủ thông tin trả lời hay không (`any_contains_answer`).

## Nhãn từng chunk
- `relevant`: chứa trực tiếp số liệu/quy định/sự kiện cần để trả lời câu hỏi.
- `partial`: cùng chủ đề nhưng thiếu thông số chính.
- `irrelevant`: không liên quan.

## Định dạng JSON đầu ra (bắt buộc)
```json
{
  "reasoning": "Đánh giá nhanh các chunk truy hồi được.",
  "chunks": [
    {"rank": 1, "verdict": "relevant | partial | irrelevant"}
  ],
  "any_contains_answer": 1
}
```
