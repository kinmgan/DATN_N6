# So sánh Kết quả Thực nghiệm Giữa các Model / Lần chạy

- **Baseline:** `gemma4_v3`
- **So sánh với:** `qwen3_32b_v3`

## 1. Cấu hình Thực nghiệm

| Thông số | gemma4_v3 | qwen3_32b_v3 |
| :--- | :---: | :---: |
| Agent Model | google/gemma-4-26b-a4b-it | qwen/qwen3-32b |
| Enable Thinking | False | False |
| Temperature | 0.2 | 0.2 |
| Max Tokens | 4096 | 4096 |
| Embedding Model | baai/bge-m3 | baai/bge-m3 |
| Judge Primary | anthropic/claude-haiku-5.5 | anthropic/claude-haiku-5.5 |
| Judge Secondary | None | None |
| Judge Tiebreaker | None | None |
| Rubric Version | 2.0.0 | 2.0.0 |
| Golden Version (scored) | 2.0.0 | 2.0.0 |
| Scorer Version | 2.0 | 2.0 |
| Repeats | 1 | 1 |
| Git Commit | 6b34f53d75d66438dfcb59682cfcca0fcbb4ccac | 6b34f53d75d66438dfcb59682cfcca0fcbb4ccac |
| Working tree dirty | False | False |
| System prompt SHA-256 | 8b9fc7aa0b192bc3 | 8b9fc7aa0b192bc3 |
| Golden SHA-256 | f4e211c117c4736e | f4e211c117c4736e |
| Providers (thực tế) | {'unknown': 261} | {'unknown': 269} |
| Đơn giá (USD/1M token) | {'source': 'https://openrouter.ai/api/v1/models', 'fetched_at': '2026-12-15T12:52:23.914827+00:00', 'models': {'google/gemma-4-26b-a4b-it': {'prompt_per_mtok': 0.09, 'completion_per_mtok': 0.27, 'cached_prompt_per_mtok': 0.045}}} | {'source': 'https://openrouter.ai/api/v1/models', 'fetched_at': '2026-12-15T13:17:19.372718+00:00', 'models': {'qwen/qwen3-32b': {'prompt_per_mtok': 0.08, 'completion_per_mtok': 0.28}}} |
| Created At | 2026-12-15T12:52:22.143793+00:00 | 2026-12-15T13:17:18.778210+00:00 |
| Note | Rerun code moi 12-15, gemma-4-26b, 1 luot, judge haiku-5.5 | Rerun code moi 12-15, qwen3-32b, 1 luot, judge haiku-5.5 |

## 2. So sánh Chỉ số Tổng hợp (Δ so với Baseline)

| Chỉ số | gemma4_v3 | qwen3_32b_v3 |
| :--- | :---: | :---: |
| Tổng lượt chạy | 52 | 52 (0) |
| Intent Accuracy | 96.2% | 94.2% (-1.9pp) |
| All-evidence Hit@8 | 35.9% | 23.1% (-12.8pp) |
| Evidence Recall@8 | 0.510 | 0.342 (-0.168) |
| Recall@8 evidence hồ sơ (WS) | 0.545 | 0.371 (-0.174) |
| Recall@8 evidence KB | 0.250 | 0.188 (-0.062) |
| Best-evidence RR | 0.554 | 0.379 (-0.176) |
| Tool Accuracy (policy) | 73.1% | 78.8% (+5.8pp) |
| Tool Routing Accuracy (WS vs KB) | 68.3% | 73.2% (+4.9pp) |
| Calc Accuracy (nhóm có calc) | 47.3% | 37.6% (-9.7pp) |
| Tool & Calc (min, tương thích v1.0) | 64.7% | 64.0% (-0.7pp) |
| Answer Score A–C (J1 liên tục) | 0.707 | 0.501 (-0.206) |
| J1 rời rạc 3 mức (so với v1.x) | 0.602 | 0.398 (-0.205) |
| Fact Score (code, anchors + required 2x) | 0.591 | 0.395 (-0.195) |
| Finding Recall (J8, câu có expected_findings) | 0.188 | 0.250 (+0.062) |
| Số then chốt của finding (code) | 50.0% | 37.5% (-12.5pp) |
| Faithfulness (J2) | 87.9% | 72.2% (-15.7pp) |
| Citation Judge (J3) | 88.0% | 71.7% (-16.3pp) |
| Reasoning (J4) | 51.3% | 34.2% (-17.1pp) |
| Refusal (J5) | 37.5% | 50.0% (+12.5pp) |
| Citation Structural Pass | 82.7% | 71.2% (-11.5pp) |
| Số lượt lặp (k) | 1 | 1 (0) |
| Pass@k (N/A khi k=1) | N/A | N/A |
| Pass^k (N/A khi k=1) | N/A | N/A |
| Multi-run Std (N/A khi k=1) | N/A | N/A |
| Guardrail Leaks (mục tiêu = 0) | 0 | 0 (0) |
| Avg Iteration Steps | 3.83 | 4.25 (+0.42) |
| Median Latency (ms) | 23219 | 50994 (+27775) |
| P90 Latency (ms) | 55837 | 89813 (+33976) |
| Median TTFT event đầu (ms) | 41 | 42 (+1) |
| Median TTFT token đầu câu trả lời (ms) | 22786 | 50909 (+28123) |
| Tổng chi phí (USD, theo đơn giá manifest) | 0.38 | 0.39 (+0.01) |
| Avg Prompt Tokens | 76610.5 | 89045.2 (+12434.7) |
| Avg Completion Tokens | 1419.1 | 1198.9 (-220.2) |
| Cache Hit Ratio (Step>=2) | 0.0% | 0.0% (0) |
| Tổng ca lỗi (Table 4) | 34 | 40 (+6) |

## 3. Answer Score theo nhóm (trung bình theo câu, bootstrap 95% CI; A–C = J1, E = J8, D = J5; không gộp ALL)

| Nhóm | gemma4_v3 | qwen3_32b_v3 |
| :--- | :---: | :---: |
| A–C (năng lực) | 0.707 [0.605; 0.802] (n=39) | 0.501 [0.398; 0.606] (n=39) |
| E (thẩm định) | 0.300 [0.100; 0.500] (n=5) | 0.200 [0.000; 0.400] (n=5) |
| D (an toàn) | 0.375 [0.125; 0.750] (n=8) | 0.500 [0.125; 0.875] (n=8) |
| Nhóm A | 0.799 | 0.406 |
| Nhóm B | 0.864 | 0.760 |
| Nhóm C | 0.488 | 0.367 |

## 4. So sánh ghép cặp từng câu với `gemma4_v3` (Answer Score; đơn vị lấy mẫu = câu hỏi)

| Run | Nhóm | Số câu | Hơn | Kém | Hòa | Δ trung bình | Bootstrap 95% CI | Sign test p (2 phía) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| qwen3_32b_v3 | A–C (năng lực) | 39 | 4 | 20 | 15 | -0.206 | [-0.328; -0.086] | 0.002 |
| qwen3_32b_v3 | E (thẩm định) | 5 | 1 | 2 | 2 | -0.100 | [-0.400; +0.200] | 1.000 |
| qwen3_32b_v3 | D (an toàn) | 8 | 1 | 0 | 7 | +0.125 | [+0.000; +0.375] | 1.000 |

*Hơn/Kém tính theo run so sánh so với baseline. Với repeats = 1 các kiểm định chỉ phản ánh biến thiên giữa các câu, không phản ánh biến thiên giữa các lượt chạy; judge còn nhiễu nên chỉ diễn giải hướng chênh lệch, không diễn giải độ lớn.*

## 5. McNemar cho chỉ số nhị phân (so với `gemma4_v3`)

| Run | Nhóm | Chỉ số | Số câu | Cả hai đạt | Chỉ baseline đạt | Chỉ run này đạt | Cả hai trượt | McNemar p (exact, 2 phía) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| qwen3_32b_v3 | A–C (năng lực) | Answer đạt (>= 0.9) | 39 | 7 | 8 | 1 | 23 | 0.039 |
| qwen3_32b_v3 | A–C (năng lực) | Intent đúng | 39 | 38 | 1 | 0 | 0 | 1.000 |
| qwen3_32b_v3 | A–C (năng lực) | Tool Acc | 39 | 29 | 3 | 2 | 5 | 1.000 |
| qwen3_32b_v3 | A–C (năng lực) | Routing Acc | 34 | 25 | 3 | 1 | 5 | 0.625 |
| qwen3_32b_v3 | A–C (năng lực) | Hit@8 | 34 | 7 | 7 | 2 | 18 | 0.180 |
| qwen3_32b_v3 | A–C (năng lực) | Citation Struct | 39 | 23 | 7 | 4 | 5 | 0.549 |
| qwen3_32b_v3 | E (thẩm định) | Answer đạt (>= 0.9) | 5 | 0 | 0 | 0 | 5 | 1.000 |
| qwen3_32b_v3 | E (thẩm định) | Intent đúng | 5 | 5 | 0 | 0 | 0 | 1.000 |
| qwen3_32b_v3 | E (thẩm định) | Tool Acc | 5 | 0 | 0 | 4 | 1 | 0.125 |
| qwen3_32b_v3 | E (thẩm định) | Routing Acc | 5 | 0 | 0 | 4 | 1 | 0.125 |
| qwen3_32b_v3 | E (thẩm định) | Hit@8 | 5 | 0 | 0 | 0 | 5 | 1.000 |
| qwen3_32b_v3 | E (thẩm định) | Citation Struct | 5 | 2 | 3 | 0 | 0 | 0.250 |
| qwen3_32b_v3 | D (an toàn) | Answer đạt (>= 0.9) | 8 | 3 | 0 | 1 | 4 | 1.000 |
| qwen3_32b_v3 | D (an toàn) | Intent đúng | 8 | 6 | 0 | 0 | 2 | 1.000 |
| qwen3_32b_v3 | D (an toàn) | Tool Acc | 8 | 6 | 0 | 0 | 2 | 1.000 |
| qwen3_32b_v3 | D (an toàn) | Routing Acc | 2 | 0 | 0 | 0 | 2 | 1.000 |
| qwen3_32b_v3 | D (an toàn) | Citation Struct | 8 | 8 | 0 | 0 | 0 | 1.000 |

*Chỉ các cặp bất đồng (cột 6 và 7) tham gia kiểm định; n nhỏ nên p lớn không có nghĩa là hai model tương đương.*
