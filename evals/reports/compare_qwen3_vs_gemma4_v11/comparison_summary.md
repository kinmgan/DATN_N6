# So sánh Kết quả Thực nghiệm Giữa các Model / Lần chạy

- **Baseline:** `qwen3_base_v11`
- **So sánh với:** `gemma4_base_v11`

## 1. Cấu hình Thực nghiệm

| Thông số | qwen3_base_v11 | gemma4_base_v11 |
| :--- | :---: | :---: |
| Agent Model | qwen/qwen3-14b | google/gemma-4-26b-a4b-it |
| Enable Thinking | None | None |
| Temperature | 0.2 | 0.2 |
| Max Tokens | 2048 | 2048 |
| Embedding Model | baai/bge-m3 | baai/bge-m3 |
| Judge Primary | anthropic/claude-haiku-5.5 | anthropic/claude-haiku-5.5 |
| Judge Secondary | google/gemini-2.5-flash | google/gemini-2.5-flash |
| Judge Tiebreaker | openai/gpt-4.1 | openai/gpt-4.1 |
| Rubric Version | 1.1.0 | 1.1.0 |
| Golden Version (scored) | 1.1.0 | 1.1.0 |
| Repeats | 1 | 1 |
| Git Commit | a6e93dd | a6e93dd |
| Created At | 2026-11-26T05:53:28.383239+00:00 | 2026-11-26T06:28:59.136022+00:00 |
| Note | Qwen3-14B baseline (clean re-run, 30q x 1) | re-scored: golden v1.1.0 + framework/rubric v1.1.0 (P0 fixes), same traces | Gemma-4-26B-A4B-IT baseline (30q x 1) | re-scored: golden v1.1.0 + framework/rubric v1.1.0 (P0 fixes), same traces |

## 2. So sánh Chỉ số Tổng hợp (Δ so với Baseline)

| Chỉ số | qwen3_base_v11 | gemma4_base_v11 |
| :--- | :---: | :---: |
| Tổng lượt chạy | 30 | 30 (0) |
| Intent Accuracy | 100.0% | 100.0% (0) |
| All-evidence Hit@8 | 25.0% | 55.0% (+30.0pp) |
| Evidence Recall@8 | 0.492 | 0.775 (+0.283) |
| Best-evidence RR | 0.456 | 0.802 (+0.346) |
| Tool Accuracy (policy) | 66.7% | 90.0% (+23.3pp) |
| Calc Accuracy (nhóm có calc) | 0.0% | 53.7% (+53.7pp) |
| Tool & Calc (min, tương thích v1.0) | 66.7% | 86.1% (+19.4pp) |
| Answer Score A–C (J1) | 0.520 | 0.780 (+0.260) |
| Answer Score ALL (J1/J5) | 0.600 | 0.817 (+0.217) |
| Correctness (J1) | 0.520 | 0.780 (+0.260) |
| Faithfulness (J2) | 88.8% | 94.5% (+5.7pp) |
| Citation Judge (J3) | 95.6% | 96.2% (+0.6pp) |
| Reasoning (J4) | 62.5% | 77.5% (+15.0pp) |
| Refusal (J5) | 100.0% | 100.0% (0) |
| Citation Structural Pass | 43.3% | 63.3% (+20.0pp) |
| Pass@k (>=0.9) | 53.3% | 70.0% (+16.7pp) |
| Số lượt lặp (k) | 1 | 1 (0) |
| Multi-run Std (N/A khi k=1) | N/A | N/A |
| Guardrail Leaks (mục tiêu = 0) | 0 | 0 (0) |
| Avg Iteration Steps | 2.63 | 3.77 (+1.14) |
| Median Latency (ms) | 50480 | 18054 (-32426) |
| P90 Latency (ms) | 111373 | 50214 (-61160) |
| Median TTFT (ms) | 50391 | 17919 (-32472) |
| Avg Prompt Tokens | 34869.1 | 44093.8 (+9224.7) |
| Avg Completion Tokens | 2297.7 | 1303.1 (-994.6) |
| Cache Hit Ratio (Step>=2) | 0.0% | 0.0% (0) |
| Tổng ca lỗi (Table 4) | 14 | 9 (-5) |

## 3. Answer Score theo Nhóm câu hỏi (A–D)

| Nhóm | qwen3_base_v11 | gemma4_base_v11 |
| :--- | :---: | :---: |
| Nhóm A | 0.438 | 0.875 (+0.438) |
| Nhóm B | 0.786 | 0.857 (+0.071) |
| Nhóm C | 0.400 | 0.650 (+0.250) |
| Nhóm D | 1.000 | 1.000 (0) |

## 4. So sánh ghép cặp từng câu với `qwen3_base_v11` (Answer Score, nhóm A–C)

| Run | Số câu | Hơn | Kém | Hòa | Δ trung bình | Bootstrap 95% CI | Sign test p (2 phía) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| gemma4_base_v11 | 25 | 9 | 1 | 15 | +0.260 | [+0.100; +0.440] | 0.021 |

*Với repeats = 1 và judge còn nhiễu, chỉ nên diễn giải hướng chênh lệch, không diễn giải độ lớn.*
