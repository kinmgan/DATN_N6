# Evals
Bộ câu hỏi chuẩn + script đánh giá agent (đặt ở đây). Gợi ý: `questions.jsonl` (câu hỏi, nguồn kỳ vọng, đáp án),
`run_eval.py` gọi `POST .../ask` (SSE) hoặc `AgentLoop` trực tiếp với `FakeLLMGateway`/vLLM thật, chấm đúng/trích dẫn đúng.
