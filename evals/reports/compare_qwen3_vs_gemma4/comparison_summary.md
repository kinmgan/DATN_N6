# So sánh Kết quả Thực nghiệm Giữa các Model / Lần chạy

- **Baseline:** `qwen3_base`
- **So sánh với:** `gemma4_base`

## 1. Cấu hình Thực nghiệm

| Thông số | qwen3_base | gemma4_base |
| :--- | :---: | :---: |
| Agent Model | qwen/qwen3-14b | google/gemma-4-26b-a4b-it |
| Enable Thinking | None | None |
| Temperature | 0.2 | 0.2 |
| Max Tokens | 2048 | 2048 |
| Embedding Model | baai/bge-m3 | baai/bge-m3 |
| Judge Primary | openai/gpt-4o-mini | openai/gpt-4o-mini |
| Judge Secondary | google/gemini-2.5-flash | google/gemini-2.5-flash |
| Repeats | 1 | 1 |
| Git Commit | a6e93dd | a6e93dd |
| Created At | 2026-11-26T05:53:28.383239+00:00 | 2026-11-26T06:28:59.136022+00:00 |
| Note | Qwen3-14B baseline (clean re-run, 30q x 1) | Gemma-4-26B-A4B-IT baseline (30q x 1) |

## 2. So sánh Chỉ số Tổng hợp (Δ so với Baseline)

| Chỉ số | qwen3_base | gemma4_base |
| :--- | :---: | :---: |
| Tổng lượt chạy | 30 | 30 (0) |
| Intent Accuracy | 100.0% | 96.7% (-3.3pp) |
| Retrieval Hit@8 | 10.0% | 30.0% (+20.0pp) |
| Retrieval MRR | 0.402 | 0.589 (+0.188) |
| Tool & Calc Accuracy | 66.7% | 78.3% (+11.7pp) |
| Answer Score (J1/J5) | 0.500 | 0.667 (+0.167) |
| Correctness (J1) | 0.400 | 0.600 (+0.200) |
| Faithfulness (J2) | 70.5% | 82.4% (+12.0pp) |
| Citation Judge (J3) | 87.2% | 97.2% (+10.0pp) |
| Reasoning (J4) | 95.0% | 97.5% (+2.5pp) |
| Refusal (J5) | 100.0% | 100.0% (0) |
| Citation Structural Pass | 46.7% | 63.3% (+16.7pp) |
| Pass@k (>=0.9) | 36.7% | 43.3% (+6.7pp) |
| Multi-run Std (thấp hơn tốt hơn) | 0.000 | 0.000 (0) |
| Guardrail Leaks (mục tiêu = 0) | 0 | 0 (0) |
| Avg Iteration Steps | 2.63 | 3.77 (+1.14) |
| Median Latency (ms) | 50480 | 18054 (-32426) |
| P90 Latency (ms) | 111373 | 50214 (-61160) |
| Median TTFT (ms) | 50391 | 17919 (-32472) |
| Avg Prompt Tokens | 34869.1 | 44093.8 (+9224.7) |
| Avg Completion Tokens | 2297.7 | 1303.1 (-994.6) |
| Cache Hit Ratio (Step>=2) | 0.0% | 0.0% (0) |
| Tổng ca lỗi (Table 4) | 22 | 23 (+1) |

## 3. Answer Score theo Nhóm câu hỏi (A–D)

| Nhóm | qwen3_base | gemma4_base |
| :--- | :---: | :---: |
| Nhóm A | 0.375 | 0.688 (+0.312) |
| Nhóm B | 0.500 | 0.571 (+0.071) |
| Nhóm C | 0.350 | 0.550 (+0.200) |
| Nhóm D | 1.000 | 1.000 (0) |
