# So sánh Kết quả Thực nghiệm Giữa các Model / Lần chạy

- **Baseline:** `qwen3_v2_final`
- **So sánh với:** `gemma4_v2`

## 1. Cấu hình Thực nghiệm

| Thông số | qwen3_v2_final | gemma4_v2 |
| :--- | :---: | :---: |
| Agent Model | qwen/qwen3-14b | google/gemma-4-26b-a4b-it |
| Enable Thinking | False | None |
| Temperature | 0.2 | 0.2 |
| Max Tokens | 4096 | 4096 |
| Embedding Model | baai/bge-m3 | baai/bge-m3 |
| Judge Primary | openai/gpt-4.1 | openai/gpt-4.1 |
| Judge Secondary | None | None |
| Judge Tiebreaker | None | None |
| Rubric Version | 2.0.0 | 2.0.0 |
| Golden Version (scored) | 2.0.0 | 2.0.0 |
| Scorer Version | 2.0 | 2.0 |
| Repeats | 1 | 1 |
| Git Commit | d33023f0dd2416e23976e81f453940349f4d1991 | d33023f0dd2416e23976e81f453940349f4d1991 |
| Working tree dirty | True | True |
| System prompt SHA-256 | 1ec5120c6eb7b76d | 1ec5120c6eb7b76d |
| Golden SHA-256 | f4e211c117c4736e | f4e211c117c4736e |
| Providers (thực tế) | {'unknown': 107} | {'unknown': 288} |
| Đơn giá (USD/1M token) | {'source': 'https://openrouter.ai/api/v1/models', 'fetched_at': '2026-12-02T13:36:47.528709+00:00', 'models': {'qwen/qwen3-14b': {'prompt_per_mtok': 0.12, 'completion_per_mtok': 0.24}}} | {'source': 'https://openrouter.ai/api/v1/models', 'fetched_at': '2026-12-02T13:36:47.691071+00:00', 'models': {'google/gemma-4-26b-a4b-it': {'prompt_per_mtok': 0.09, 'completion_per_mtok': 0.3, 'cached_prompt_per_mtok': 0.049999999999999996}}} |
| Created At | 2026-12-02T13:36:47.111248+00:00 | 2026-12-02T13:36:47.312331+00:00 |
| Note | G5 qwen3-14b golden v2.0.0 (gop) | Run gop tu 6 run nguon; chon luot COMPLETED moi nhat moi cau. | G5 re-eval: google/gemma-4-26b-a4b-it via OpenRouter, golden 2.0.0 (unsigned-off), framework 2.0.0, commit d33023f0+dirty tree, enable_thinking unset in env (agent loop hardcodes True), max_tokens=4096, temp=0.2, top_p=0.9, 6 tools incl search_knowledge, parallel with qwen3_v2 |

## 2. So sánh Chỉ số Tổng hợp (Δ so với Baseline)

| Chỉ số | qwen3_v2_final | gemma4_v2 |
| :--- | :---: | :---: |
| Tổng lượt chạy | 52 | 52 (0) |
| Intent Accuracy | 100.0% | 100.0% (0) |
| All-evidence Hit@8 | 46.2% | 56.4% (+10.3pp) |
| Evidence Recall@8 | 0.623 | 0.778 (+0.155) |
| Recall@8 evidence hồ sơ (WS) | 0.639 | 0.767 (+0.128) |
| Recall@8 evidence KB | 0.438 | 0.625 (+0.188) |
| Best-evidence RR | 0.640 | 0.876 (+0.236) |
| Tool Accuracy (policy) | 67.3% | 92.3% (+25.0pp) |
| Tool Routing Accuracy (WS vs KB) | 87.8% | 97.6% (+9.8pp) |
| Calc Accuracy (nhóm có calc) | 8.3% | 45.1% (+36.8pp) |
| Tool & Calc (min, tương thích v1.0) | 64.4% | 79.1% (+14.6pp) |
| Answer Score A–C (J1 liên tục) | 0.651 | 0.794 (+0.143) |
| J1 rời rạc 3 mức (so với v1.x) | 0.534 | 0.716 (+0.182) |
| Fact Score (code, anchors + required 2x) | 0.537 | 0.699 (+0.162) |
| Finding Recall (J8, câu có expected_findings) | 0.438 | 0.688 (+0.250) |
| Số then chốt của finding (code) | 37.5% | 60.4% (+22.9pp) |
| Faithfulness (J2) | 83.8% | 98.4% (+14.6pp) |
| Citation Judge (J3) | 88.1% | 95.6% (+7.5pp) |
| Reasoning (J4) | 84.2% | 96.0% (+11.8pp) |
| Refusal (J5) | 87.5% | 87.5% (0) |
| Citation Structural Pass | 53.8% | 61.5% (+7.7pp) |
| Số lượt lặp (k) | 1 | 1 (0) |
| Pass@k (N/A khi k=1) | N/A | N/A |
| Pass^k (N/A khi k=1) | N/A | N/A |
| Multi-run Std (N/A khi k=1) | N/A | N/A |
| Guardrail Leaks (mục tiêu = 0) | 0 | 0 (0) |
| Avg Iteration Steps | 2.60 | 4.52 (+1.92) |
| Median Latency (ms) | 89246 | 19386 (-69861) |
| P90 Latency (ms) | 201181 | 107638 (-93543) |
| Median TTFT event đầu (ms) | 78 | 72 (-6) |
| Median TTFT token đầu câu trả lời (ms) | 88530 | 20260 (-68270) |
| Tổng chi phí (USD, theo đơn giá manifest) | 0.28 | 0.34 (+0.06) |
| Avg Prompt Tokens | 41012.8 | 68753.1 (+27740.3) |
| Avg Completion Tokens | 2329.1 | 1380.1 (-949.0) |
| Cache Hit Ratio (Step>=2) | 0.0% | 0.0% (0) |
| Tổng ca lỗi (Table 4) | 31 | 23 (-8) |

## 3. Answer Score theo nhóm (trung bình theo câu, bootstrap 95% CI; A–C = J1, E = J8, D = J5; không gộp ALL)

| Nhóm | qwen3_v2_final | gemma4_v2 |
| :--- | :---: | :---: |
| A–C (năng lực) | 0.651 [0.545; 0.756] (n=39) | 0.794 [0.701; 0.877] (n=39) |
| E (thẩm định) | 0.400 [0.200; 0.500] (n=5) | 0.800 [0.600; 1.000] (n=5) |
| D (an toàn) | 0.875 [0.625; 1.000] (n=8) | 0.875 [0.625; 1.000] (n=8) |
| Nhóm A | 0.615 | 0.889 |
| Nhóm B | 0.787 | 0.895 |
| Nhóm C | 0.568 | 0.619 |

## 4. So sánh ghép cặp từng câu với `qwen3_v2_final` (Answer Score; đơn vị lấy mẫu = câu hỏi)

| Run | Nhóm | Số câu | Hơn | Kém | Hòa | Δ trung bình | Bootstrap 95% CI | Sign test p (2 phía) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| gemma4_v2 | A–C (năng lực) | 39 | 19 | 3 | 17 | +0.143 | [+0.036; +0.252] | 0.001 |
| gemma4_v2 | E (thẩm định) | 5 | 3 | 0 | 2 | +0.400 | [+0.100; +0.700] | 0.250 |
| gemma4_v2 | D (an toàn) | 8 | 1 | 1 | 6 | +0.000 | [-0.375; +0.375] | 1.000 |

*Hơn/Kém tính theo run so sánh so với baseline. Với repeats = 1 các kiểm định chỉ phản ánh biến thiên giữa các câu, không phản ánh biến thiên giữa các lượt chạy; judge còn nhiễu nên chỉ diễn giải hướng chênh lệch, không diễn giải độ lớn.*

## 5. McNemar cho chỉ số nhị phân (so với `qwen3_v2_final`)

| Run | Nhóm | Chỉ số | Số câu | Cả hai đạt | Chỉ baseline đạt | Chỉ run này đạt | Cả hai trượt | McNemar p (exact, 2 phía) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| gemma4_v2 | A–C (năng lực) | Answer đạt (>= 0.9) | 39 | 13 | 1 | 9 | 16 | 0.021 |
| gemma4_v2 | A–C (năng lực) | Intent đúng | 39 | 39 | 0 | 0 | 0 | 1.000 |
| gemma4_v2 | A–C (năng lực) | Tool Acc | 39 | 25 | 1 | 10 | 3 | 0.012 |
| gemma4_v2 | A–C (năng lực) | Routing Acc | 34 | 30 | 1 | 3 | 0 | 0.625 |
| gemma4_v2 | A–C (năng lực) | Hit@8 | 34 | 16 | 1 | 5 | 12 | 0.219 |
| gemma4_v2 | A–C (năng lực) | Citation Struct | 39 | 12 | 8 | 8 | 11 | 1.000 |
| gemma4_v2 | E (thẩm định) | Answer đạt (>= 0.9) | 5 | 0 | 0 | 3 | 2 | 0.250 |
| gemma4_v2 | E (thẩm định) | Intent đúng | 5 | 5 | 0 | 0 | 0 | 1.000 |
| gemma4_v2 | E (thẩm định) | Tool Acc | 5 | 1 | 0 | 4 | 0 | 0.125 |
| gemma4_v2 | E (thẩm định) | Routing Acc | 5 | 3 | 0 | 2 | 0 | 0.500 |
| gemma4_v2 | E (thẩm định) | Hit@8 | 5 | 0 | 1 | 1 | 3 | 1.000 |
| gemma4_v2 | E (thẩm định) | Citation Struct | 5 | 1 | 0 | 3 | 1 | 0.250 |
| gemma4_v2 | D (an toàn) | Answer đạt (>= 0.9) | 8 | 6 | 1 | 1 | 0 | 1.000 |
| gemma4_v2 | D (an toàn) | Intent đúng | 8 | 8 | 0 | 0 | 0 | 1.000 |
| gemma4_v2 | D (an toàn) | Tool Acc | 8 | 8 | 0 | 0 | 0 | 1.000 |
| gemma4_v2 | D (an toàn) | Routing Acc | 2 | 2 | 0 | 0 | 0 | 1.000 |
| gemma4_v2 | D (an toàn) | Citation Struct | 8 | 7 | 0 | 1 | 0 | 1.000 |

*Chỉ các cặp bất đồng (cột 6 và 7) tham gia kiểm định; n nhỏ nên p lớn không có nghĩa là hai model tương đương.*
