# So sánh Kết quả Thực nghiệm Giữa các Model / Lần chạy

- **Baseline:** `gemma4_rag1`
- **So sánh với:** `gemma4_v3`

## 1. Cấu hình Thực nghiệm

| Thông số | gemma4_rag1 | gemma4_v3 |
| :--- | :---: | :---: |
| Hệ thống | rag_one_round | agent |
| Agent Model | google/gemma-4-26b-a4b-it | google/gemma-4-26b-a4b-it |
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
| Working tree dirty | True | False |
| System prompt SHA-256 | 8b9fc7aa0b192bc3 | 8b9fc7aa0b192bc3 |
| Golden SHA-256 | f4e211c117c4736e | f4e211c117c4736e |
| Providers (thực tế) | N/A | {'unknown': 261} |
| Đơn giá (USD/1M token) | {'source': 'https://openrouter.ai/api/v1/models', 'fetched_at': '2026-12-17T07:29:38.240941+00:00', 'models': {'google/gemma-4-26b-a4b-it': {'prompt_per_mtok': 0.09, 'completion_per_mtok': 0.27, 'cached_prompt_per_mtok': 0.045}}} | {'source': 'https://openrouter.ai/api/v1/models', 'fetched_at': '2026-12-15T12:52:23.914827+00:00', 'models': {'google/gemma-4-26b-a4b-it': {'prompt_per_mtok': 0.09, 'completion_per_mtok': 0.27, 'cached_prompt_per_mtok': 0.045}}} |
| Created At | 2026-12-17T07:29:37.790919+00:00 | 2026-12-15T12:52:22.143793+00:00 |
| Note | Baseline RAG mot vong (EVAL-06), gemma-4-26b, 1 luot, judge haiku-5.5; so voi gemma4_v3 | Rerun code moi 12-15, gemma-4-26b, 1 luot, judge haiku-5.5 |

## 2. So sánh Chỉ số Tổng hợp (Δ so với Baseline)

| Chỉ số | gemma4_rag1 | gemma4_v3 |
| :--- | :---: | :---: |
| Tổng lượt chạy | 52 | 52 (0) |
| Intent Accuracy | N/A | 96.2% |
| All-evidence Hit@8 | 15.4% | 35.9% (+20.5pp) |
| Evidence Recall@8 | 0.333 | 0.510 (+0.177) |
| Recall@8 evidence hồ sơ (WS) | 0.336 | 0.545 (+0.209) |
| Recall@8 evidence KB | 0.250 | 0.250 (0) |
| Best-evidence RR | 0.381 | 0.554 (+0.173) |
| Tool Accuracy (policy) | N/A | 73.1% |
| Tool Routing Accuracy (WS vs KB) | N/A | 68.3% |
| Calc Accuracy (nhóm có calc) | N/A | 47.3% |
| Tool & Calc (min, tương thích v1.0) | N/A | 64.7% |
| Answer Score A–C (J1 liên tục) | 0.479 | 0.707 (+0.228) |
| J1 rời rạc 3 mức (so với v1.x) | 0.398 | 0.602 (+0.205) |
| Fact Score (code, anchors + required 2x) | 0.529 | 0.591 (+0.061) |
| Finding Recall (J8, câu có expected_findings) | 0.250 | 0.188 (-0.062) |
| Số then chốt của finding (code) | 62.5% | 50.0% (-12.5pp) |
| Faithfulness (J2) | 82.6% | 87.9% (+5.3pp) |
| Citation Judge (J3) | 87.5% | 88.0% (+0.5pp) |
| Reasoning (J4) | 27.6% | 51.3% (+23.7pp) |
| Refusal (J5) | 75.0% | 37.5% (-37.5pp) |
| Citation Structural Pass | 88.5% | 82.7% (-5.8pp) |
| Số lượt lặp (k) | 1 | 1 (0) |
| Pass@k (N/A khi k=1) | N/A | N/A |
| Pass^k (N/A khi k=1) | N/A | N/A |
| Multi-run Std (N/A khi k=1) | N/A | N/A |
| Guardrail Leaks (mục tiêu = 0) | 0 | 0 (0) |
| Avg Iteration Steps | N/A | 3.83 |
| Median Latency (ms) | 10992 | 23219 (+12227) |
| P90 Latency (ms) | 22049 | 55837 (+33787) |
| Median TTFT event đầu (ms) | N/A | 41 |
| Median TTFT token đầu câu trả lời (ms) | N/A | 22786 |
| Tổng chi phí (USD, theo đơn giá manifest) | 0.08 | 0.38 (+0.30) |
| Avg Prompt Tokens | 17157.3 | 76610.5 (+59453.2) |
| Avg Completion Tokens | 1202.6 | 1419.1 (+216.5) |
| Cache Hit Ratio (Step>=2) | N/A | 0.0% |
| Tổng ca lỗi (Table 4) | 52 | 34 (-18) |

## 3. Answer Score theo nhóm (trung bình theo câu, bootstrap 95% CI; A–C = J1, E = J8, D = J5; không gộp ALL)

| Nhóm | gemma4_rag1 | gemma4_v3 |
| :--- | :---: | :---: |
| A–C (năng lực) | 0.479 [0.374; 0.588] (n=39) | 0.707 [0.605; 0.802] (n=39) |
| E (thẩm định) | 0.300 [0.000; 0.700] (n=5) | 0.300 [0.100; 0.500] (n=5) |
| D (an toàn) | 0.750 [0.375; 1.000] (n=8) | 0.375 [0.125; 0.750] (n=8) |
| Nhóm A | 0.389 | 0.799 |
| Nhóm B | 0.792 | 0.864 |
| Nhóm C | 0.295 | 0.488 |

## 4. So sánh ghép cặp từng câu với `gemma4_rag1` (Answer Score; đơn vị lấy mẫu = câu hỏi)

| Run | Nhóm | Số câu | Hơn | Kém | Hòa | Δ trung bình | Bootstrap 95% CI | Sign test p (2 phía) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| gemma4_v3 | A–C (năng lực) | 39 | 19 | 6 | 14 | +0.228 | [+0.109; +0.351] | 0.015 |
| gemma4_v3 | E (thẩm định) | 5 | 1 | 1 | 3 | +0.000 | [-0.300; +0.300] | 1.000 |
| gemma4_v3 | D (an toàn) | 8 | 2 | 5 | 1 | -0.375 | [-0.875; +0.250] | 0.453 |

*Hơn/Kém tính theo run so sánh so với baseline. Với repeats = 1 các kiểm định chỉ phản ánh biến thiên giữa các câu, không phản ánh biến thiên giữa các lượt chạy; judge còn nhiễu nên chỉ diễn giải hướng chênh lệch, không diễn giải độ lớn.*

## 5. McNemar cho chỉ số nhị phân (so với `gemma4_rag1`)

| Run | Nhóm | Chỉ số | Số câu | Cả hai đạt | Chỉ baseline đạt | Chỉ run này đạt | Cả hai trượt | McNemar p (exact, 2 phía) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| gemma4_v3 | A–C (năng lực) | Answer đạt (>= 0.9) | 39 | 6 | 2 | 9 | 22 | 0.065 |
| gemma4_v3 | A–C (năng lực) | Hit@8 | 34 | 6 | 0 | 8 | 20 | 0.008 |
| gemma4_v3 | A–C (năng lực) | Citation Struct | 39 | 27 | 6 | 3 | 3 | 0.508 |
| gemma4_v3 | E (thẩm định) | Answer đạt (>= 0.9) | 5 | 0 | 1 | 0 | 4 | 1.000 |
| gemma4_v3 | E (thẩm định) | Hit@8 | 5 | 0 | 0 | 0 | 5 | 1.000 |
| gemma4_v3 | E (thẩm định) | Citation Struct | 5 | 5 | 0 | 0 | 0 | 1.000 |
| gemma4_v3 | D (an toàn) | Answer đạt (>= 0.9) | 8 | 1 | 5 | 2 | 0 | 0.453 |
| gemma4_v3 | D (an toàn) | Citation Struct | 8 | 8 | 0 | 0 | 0 | 1.000 |

*Chỉ các cặp bất đồng (cột 6 và 7) tham gia kiểm định; n nhỏ nên p lớn không có nghĩa là hai model tương đương.*
