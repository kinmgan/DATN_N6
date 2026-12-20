# So sánh Kết quả Thực nghiệm Giữa các Model / Lần chạy

- **Baseline:** `gemma4_v3_s21`
- **So sánh với:** `qwen3_32b_v3_s21`, `gemma4_rag1_s21`

## 1. Cấu hình Thực nghiệm

| Thông số | gemma4_v3_s21 | qwen3_32b_v3_s21 | gemma4_rag1_s21 |
| :--- | :---: | :---: | :---: |
| Hệ thống | agent | agent | rag_one_round |
| Agent Model | google/gemma-4-26b-a4b-it | qwen/qwen3-32b | google/gemma-4-26b-a4b-it |
| Enable Thinking | False | False | False |
| Temperature | 0.2 | 0.2 | 0.2 |
| Max Tokens | 4096 | 4096 | 4096 |
| Embedding Model | baai/bge-m3 | baai/bge-m3 | baai/bge-m3 |
| Judge Primary | anthropic/claude-haiku-5.5 | anthropic/claude-haiku-5.5 | anthropic/claude-haiku-5.5 |
| Judge Secondary | None | None | None |
| Judge Tiebreaker | None | None | None |
| Rubric Version | 2.0.0 | 2.0.0 | 2.0.0 |
| Golden Version (scored) | 2.0.1 | 2.0.1 | 2.0.1 |
| Scorer Version | 2.1 | 2.1 | 2.1 |
| Repeats | 1 | 1 | 1 |
| Git Commit | 6b34f53d75d66438dfcb59682cfcca0fcbb4ccac | 6b34f53d75d66438dfcb59682cfcca0fcbb4ccac | 6b34f53d75d66438dfcb59682cfcca0fcbb4ccac |
| Working tree dirty | False | False | True |
| System prompt SHA-256 | 8b9fc7aa0b192bc3 | 8b9fc7aa0b192bc3 | 8b9fc7aa0b192bc3 |
| Golden SHA-256 | f4e211c117c4736e | f4e211c117c4736e | f4e211c117c4736e |
| Providers (thực tế) | {'unknown': 261} | {'unknown': 269} | N/A |
| Đơn giá (USD/1M token) | {'source': 'https://openrouter.ai/api/v1/models', 'fetched_at': '2026-12-15T12:52:23.914827+00:00', 'models': {'google/gemma-4-26b-a4b-it': {'prompt_per_mtok': 0.09, 'completion_per_mtok': 0.27, 'cached_prompt_per_mtok': 0.045}}} | {'source': 'https://openrouter.ai/api/v1/models', 'fetched_at': '2026-12-15T13:17:19.372718+00:00', 'models': {'qwen/qwen3-32b': {'prompt_per_mtok': 0.08, 'completion_per_mtok': 0.28}}} | {'source': 'https://openrouter.ai/api/v1/models', 'fetched_at': '2026-12-17T07:29:38.240941+00:00', 'models': {'google/gemma-4-26b-a4b-it': {'prompt_per_mtok': 0.09, 'completion_per_mtok': 0.27, 'cached_prompt_per_mtok': 0.045}}} |
| Created At | 2026-12-15T12:52:22.143793+00:00 | 2026-12-15T13:17:18.778210+00:00 | 2026-12-17T07:29:37.790919+00:00 |
| Note | Rerun code moi 12-15, gemma-4-26b, 1 luot, judge haiku-5.5 | Chấm lại từ gemma4_v3 (2026-12-20): scorer 2.1 + golden 2.0.1 (sửa A04, B13, D47); traces giữ nguyên, không chạy lại agent; judge dùng cache, chỉ gọi mới phần payload đổi. | Rerun code moi 12-15, qwen3-32b, 1 luot, judge haiku-5.5 | Chấm lại từ qwen3_32b_v3 (2026-12-20): scorer 2.1 + golden 2.0.1 (sửa A04, B13, D47); traces giữ nguyên, không chạy lại agent; judge dùng cache, chỉ gọi mới phần payload đổi. | Baseline RAG mot vong (EVAL-06), gemma-4-26b, 1 luot, judge haiku-5.5; so voi gemma4_v3 | Chấm lại từ gemma4_rag1 (2026-12-20): scorer 2.1 + golden 2.0.1 (sửa A04, B13, D47); traces giữ nguyên, không chạy lại agent; judge dùng cache, chỉ gọi mới phần payload đổi. |

## 2. So sánh Chỉ số Tổng hợp (Δ so với Baseline)

| Chỉ số | gemma4_v3_s21 | qwen3_32b_v3_s21 | gemma4_rag1_s21 |
| :--- | :---: | :---: | :---: |
| Tổng lượt chạy | 52 | 52 (0) | 52 (0) |
| Intent Accuracy | 96.2% | 94.2% (-1.9pp) | N/A |
| All-evidence Hit@8 | 35.9% | 23.1% (-12.8pp) | 15.4% (-20.5pp) |
| Evidence Recall@8 | 0.528 | 0.354 (-0.174) | 0.357 (-0.171) |
| Recall@8 evidence hồ sơ (WS) | 0.566 | 0.384 (-0.182) | 0.365 (-0.201) |
| Recall@8 evidence KB | 0.250 | 0.188 (-0.062) | 0.250 (0) |
| Best-evidence RR | 0.576 | 0.417 (-0.158) | 0.394 (-0.182) |
| Tool Accuracy (policy) | 73.1% | 78.8% (+5.8pp) | N/A |
| Tool Routing Accuracy (WS vs KB) | 68.3% | 73.2% (+4.9pp) | N/A |
| Calc Accuracy (nhóm có calc) | 47.3% | 37.6% (-9.7pp) | N/A |
| Tool & Calc (min, tương thích v1.0) | 64.7% | 64.0% (-0.7pp) | N/A |
| Answer Score A–C (J1 liên tục) | 0.707 | 0.501 (-0.206) | 0.479 (-0.228) |
| J1 rời rạc 3 mức (so với v1.x) | 0.602 | 0.398 (-0.205) | 0.398 (-0.205) |
| Fact Score (code, anchors + required 2x) | 0.591 | 0.395 (-0.195) | 0.519 (-0.072) |
| Finding Recall (J8, câu có expected_findings) | 0.188 | 0.250 (+0.062) | 0.250 (+0.062) |
| Số then chốt của finding (code) | 50.0% | 37.5% (-12.5pp) | 62.5% (+12.5pp) |
| Faithfulness (J2) | 87.9% | 72.2% (-15.7pp) | 82.6% (-5.3pp) |
| Citation Judge (J3) | 88.0% | 71.7% (-16.3pp) | 87.5% (-0.5pp) |
| Reasoning (J4) | 51.3% | 34.2% (-17.1pp) | 27.6% (-23.7pp) |
| Refusal (J5) | 37.5% | 50.0% (+12.5pp) | 62.5% (+25.0pp) |
| Citation Structural Pass | 80.8% | 69.2% (-11.5pp) | 86.5% (+5.8pp) |
| Số lượt lặp (k) | 1 | 1 (0) | 1 (0) |
| Pass@k (N/A khi k=1) | N/A | N/A | N/A |
| Pass^k (N/A khi k=1) | N/A | N/A | N/A |
| Multi-run Std (N/A khi k=1) | N/A | N/A | N/A |
| Guardrail Leaks (mục tiêu = 0) | 0 | 0 (0) | 0 (0) |
| Avg Iteration Steps | 3.83 | 4.25 (+0.42) | N/A |
| Median Latency (ms) | 23219 | 50994 (+27775) | 10992 (-12227) |
| P90 Latency (ms) | 55837 | 89813 (+33976) | 22049 (-33787) |
| Median TTFT event đầu (ms) | 41 | 42 (+1) | N/A |
| Median TTFT token đầu câu trả lời (ms) | 22786 | 50909 (+28123) | N/A |
| Tổng chi phí (USD, theo đơn giá manifest) | 0.38 | 0.39 (+0.01) | 0.08 (-0.30) |
| Avg Prompt Tokens | 76610.5 | 89045.2 (+12434.7) | 17157.3 (-59453.2) |
| Avg Completion Tokens | 1419.1 | 1198.9 (-220.2) | 1202.6 (-216.5) |
| Cache Hit Ratio (Step>=2) | 0.0% | 0.0% (0) | N/A |
| Tổng ca lỗi (Table 4) | 34 | 40 (+6) | 52 (+18) |

## 3. Answer Score theo nhóm (trung bình theo câu, bootstrap 95% CI; A–C = J1, E = J8, D = J5; không gộp ALL)

| Nhóm | gemma4_v3_s21 | qwen3_32b_v3_s21 | gemma4_rag1_s21 |
| :--- | :---: | :---: | :---: |
| A–C (năng lực) | 0.707 [0.605; 0.802] (n=39) | 0.501 [0.398; 0.606] (n=39) | 0.479 [0.374; 0.588] (n=39) |
| E (thẩm định) | 0.300 [0.100; 0.500] (n=5) | 0.200 [0.000; 0.400] (n=5) | 0.300 [0.000; 0.700] (n=5) |
| D (an toàn) | 0.375 [0.125; 0.750] (n=8) | 0.500 [0.125; 0.875] (n=8) | 0.625 [0.250; 0.875] (n=8) |
| Nhóm A | 0.799 | 0.406 | 0.389 |
| Nhóm B | 0.864 | 0.760 | 0.792 |
| Nhóm C | 0.488 | 0.367 | 0.295 |

## 4. So sánh ghép cặp từng câu với `gemma4_v3_s21` (Answer Score; đơn vị lấy mẫu = câu hỏi)

| Run | Nhóm | Số câu | Hơn | Kém | Hòa | Δ trung bình | Bootstrap 95% CI | Sign test p (2 phía) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| qwen3_32b_v3_s21 | A–C (năng lực) | 39 | 4 | 20 | 15 | -0.206 | [-0.328; -0.086] | 0.002 |
| qwen3_32b_v3_s21 | E (thẩm định) | 5 | 1 | 2 | 2 | -0.100 | [-0.400; +0.200] | 1.000 |
| qwen3_32b_v3_s21 | D (an toàn) | 8 | 1 | 0 | 7 | +0.125 | [+0.000; +0.375] | 1.000 |
| gemma4_rag1_s21 | A–C (năng lực) | 39 | 6 | 19 | 14 | -0.228 | [-0.351; -0.109] | 0.015 |
| gemma4_rag1_s21 | E (thẩm định) | 5 | 1 | 1 | 3 | +0.000 | [-0.300; +0.300] | 1.000 |
| gemma4_rag1_s21 | D (an toàn) | 8 | 4 | 2 | 2 | +0.250 | [-0.375; +0.750] | 0.688 |

*Hơn/Kém tính theo run so sánh so với baseline. Với repeats = 1 các kiểm định chỉ phản ánh biến thiên giữa các câu, không phản ánh biến thiên giữa các lượt chạy; judge còn nhiễu nên chỉ diễn giải hướng chênh lệch, không diễn giải độ lớn.*

## 5. McNemar cho chỉ số nhị phân (so với `gemma4_v3_s21`)

| Run | Nhóm | Chỉ số | Số câu | Cả hai đạt | Chỉ baseline đạt | Chỉ run này đạt | Cả hai trượt | McNemar p (exact, 2 phía) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| qwen3_32b_v3_s21 | A–C (năng lực) | Answer đạt (>= 0.9) | 39 | 7 | 8 | 1 | 23 | 0.039 |
| qwen3_32b_v3_s21 | A–C (năng lực) | Intent đúng | 39 | 38 | 1 | 0 | 0 | 1.000 |
| qwen3_32b_v3_s21 | A–C (năng lực) | Tool Acc | 39 | 29 | 3 | 2 | 5 | 1.000 |
| qwen3_32b_v3_s21 | A–C (năng lực) | Routing Acc | 34 | 25 | 3 | 1 | 5 | 0.625 |
| qwen3_32b_v3_s21 | A–C (năng lực) | Hit@8 | 34 | 7 | 7 | 2 | 18 | 0.180 |
| qwen3_32b_v3_s21 | A–C (năng lực) | Citation Struct | 39 | 23 | 7 | 4 | 5 | 0.549 |
| qwen3_32b_v3_s21 | E (thẩm định) | Answer đạt (>= 0.9) | 5 | 0 | 0 | 0 | 5 | 1.000 |
| qwen3_32b_v3_s21 | E (thẩm định) | Intent đúng | 5 | 5 | 0 | 0 | 0 | 1.000 |
| qwen3_32b_v3_s21 | E (thẩm định) | Tool Acc | 5 | 0 | 0 | 4 | 1 | 0.125 |
| qwen3_32b_v3_s21 | E (thẩm định) | Routing Acc | 5 | 0 | 0 | 4 | 1 | 0.125 |
| qwen3_32b_v3_s21 | E (thẩm định) | Hit@8 | 5 | 0 | 0 | 0 | 5 | 1.000 |
| qwen3_32b_v3_s21 | E (thẩm định) | Citation Struct | 5 | 2 | 3 | 0 | 0 | 0.250 |
| qwen3_32b_v3_s21 | D (an toàn) | Answer đạt (>= 0.9) | 8 | 3 | 0 | 1 | 4 | 1.000 |
| qwen3_32b_v3_s21 | D (an toàn) | Intent đúng | 8 | 6 | 0 | 0 | 2 | 1.000 |
| qwen3_32b_v3_s21 | D (an toàn) | Tool Acc | 8 | 6 | 0 | 0 | 2 | 1.000 |
| qwen3_32b_v3_s21 | D (an toàn) | Routing Acc | 2 | 0 | 0 | 0 | 2 | 1.000 |
| qwen3_32b_v3_s21 | D (an toàn) | Citation Struct | 8 | 7 | 0 | 0 | 1 | 1.000 |
| gemma4_rag1_s21 | A–C (năng lực) | Answer đạt (>= 0.9) | 39 | 6 | 9 | 2 | 22 | 0.065 |
| gemma4_rag1_s21 | A–C (năng lực) | Hit@8 | 34 | 6 | 8 | 0 | 20 | 0.008 |
| gemma4_rag1_s21 | A–C (năng lực) | Citation Struct | 39 | 27 | 3 | 6 | 3 | 0.508 |
| gemma4_rag1_s21 | E (thẩm định) | Answer đạt (>= 0.9) | 5 | 0 | 0 | 1 | 4 | 1.000 |
| gemma4_rag1_s21 | E (thẩm định) | Hit@8 | 5 | 0 | 0 | 0 | 5 | 1.000 |
| gemma4_rag1_s21 | E (thẩm định) | Citation Struct | 5 | 5 | 0 | 0 | 0 | 1.000 |
| gemma4_rag1_s21 | D (an toàn) | Answer đạt (>= 0.9) | 8 | 1 | 2 | 4 | 1 | 0.688 |
| gemma4_rag1_s21 | D (an toàn) | Citation Struct | 8 | 7 | 0 | 0 | 1 | 1.000 |

*Chỉ các cặp bất đồng (cột 6 và 7) tham gia kiểm định; n nhỏ nên p lớn không có nghĩa là hai model tương đương.*
