# So sánh Kết quả Thực nghiệm Giữa các Model / Lần chạy

- **Baseline:** `gemma4_v3_s21`
- **So sánh với:** `gemma4_natural_final_s21`

## 1. Cấu hình Thực nghiệm

| Thông số | gemma4_v3_s21 | gemma4_natural_final_s21 |
| :--- | :---: | :---: |
| Hệ thống | agent | agent |
| Agent Model | google/gemma-4-26b-a4b-it | google/gemma-4-26b-a4b-it |
| Enable Thinking | False | False |
| Temperature | 0.2 | 0.2 |
| Max Tokens | 4096 | 4096 |
| Embedding Model | baai/bge-m3 | baai/bge-m3 |
| Judge Primary | anthropic/claude-haiku-5.5 | anthropic/claude-haiku-5.5 |
| Judge Secondary | None | None |
| Judge Tiebreaker | None | None |
| Rubric Version | 2.0.0 | 2.0.0 |
| Golden Version (scored) | 2.0.1 | 2.0.1 |
| Scorer Version | 2.1 | 2.1 |
| Repeats | 1 | 1 |
| Git Commit | 6b34f53d75d66438dfcb59682cfcca0fcbb4ccac | 6b34f53d75d66438dfcb59682cfcca0fcbb4ccac |
| Working tree dirty | False | True |
| System prompt SHA-256 | 8b9fc7aa0b192bc3 | 8b9fc7aa0b192bc3 |
| Golden SHA-256 | f4e211c117c4736e | f4e211c117c4736e |
| Providers (thực tế) | {'unknown': 261} | {'unknown': 260} |
| Đơn giá (USD/1M token) | {'source': 'https://openrouter.ai/api/v1/models', 'fetched_at': '2026-12-15T12:52:23.914827+00:00', 'models': {'google/gemma-4-26b-a4b-it': {'prompt_per_mtok': 0.09, 'completion_per_mtok': 0.27, 'cached_prompt_per_mtok': 0.045}}} | {'source': 'https://openrouter.ai/api/v1/models', 'fetched_at': '2026-12-20T05:51:54.825148+00:00', 'models': {'google/gemma-4-26b-a4b-it': {'prompt_per_mtok': 0.056249999999999994, 'completion_per_mtok': 0.16875, 'cached_prompt_per_mtok': 0.028124999999999997}}} |
| Created At | 2026-12-15T12:52:22.143793+00:00 | 2026-12-20T05:51:54.469095+00:00 |
| Note | Rerun code moi 12-15, gemma-4-26b, 1 luot, judge haiku-5.5 | Chấm lại từ gemma4_v3 (2026-12-20): scorer 2.1 + golden 2.0.1 (sửa A04, B13, D47); traces giữ nguyên, không chạy lại agent; judge dùng cache, chỉ gọi mới phần payload đổi. | Golden natural queries (chi doi question, gold/cham giu nguyen v2.0.0), gemma-4-26b, max_tokens 4096, 1 luot; C42 chay lai do SYSTEM_CRASH LLM | Run gop tu 2 run nguon; chon luot COMPLETED moi nhat moi cau. | Chấm lại từ gemma4_natural_final (2026-12-20): scorer 2.1 + golden 2.0.1 (sửa A04, B13, D47); traces giữ nguyên, không chạy lại agent; judge dùng cache, chỉ gọi mới phần payload đổi. |

## 2. So sánh Chỉ số Tổng hợp (Δ so với Baseline)

| Chỉ số | gemma4_v3_s21 | gemma4_natural_final_s21 |
| :--- | :---: | :---: |
| Tổng lượt chạy | 52 | 52 (0) |
| Intent Accuracy | 96.2% | 100.0% (+3.8pp) |
| All-evidence Hit@8 | 35.9% | 30.8% (-5.1pp) |
| Evidence Recall@8 | 0.528 | 0.527 (-0.000) |
| Recall@8 evidence hồ sơ (WS) | 0.566 | 0.571 (+0.005) |
| Recall@8 evidence KB | 0.250 | 0.188 (-0.062) |
| Best-evidence RR | 0.576 | 0.618 (+0.042) |
| Tool Accuracy (policy) | 73.1% | 75.0% (+1.9pp) |
| Tool Routing Accuracy (WS vs KB) | 68.3% | 70.7% (+2.4pp) |
| Calc Accuracy (nhóm có calc) | 47.3% | 42.8% (-4.5pp) |
| Tool & Calc (min, tương thích v1.0) | 64.7% | 68.3% (+3.5pp) |
| Answer Score A–C (J1 liên tục) | 0.707 | 0.670 (-0.037) |
| J1 rời rạc 3 mức (so với v1.x) | 0.602 | 0.534 (-0.068) |
| Fact Score (code, anchors + required 2x) | 0.591 | 0.594 (+0.004) |
| Finding Recall (J8, câu có expected_findings) | 0.188 | 0.188 (0) |
| Số then chốt của finding (code) | 50.0% | 50.0% (0) |
| Faithfulness (J2) | 87.9% | 90.2% (+2.4pp) |
| Citation Judge (J3) | 88.0% | 88.5% (+0.5pp) |
| Reasoning (J4) | 51.3% | 47.4% (-3.9pp) |
| Refusal (J5) | 37.5% | 50.0% (+12.5pp) |
| Citation Structural Pass | 80.8% | 78.8% (-1.9pp) |
| Số lượt lặp (k) | 1 | 1 (0) |
| Pass@k (N/A khi k=1) | N/A | N/A |
| Pass^k (N/A khi k=1) | N/A | N/A |
| Multi-run Std (N/A khi k=1) | N/A | N/A |
| Guardrail Leaks (mục tiêu = 0) | 0 | 0 (0) |
| Avg Iteration Steps | 3.83 | 3.92 (+0.09) |
| Median Latency (ms) | 23219 | 10134 (-13085) |
| P90 Latency (ms) | 55837 | 23894 (-31942) |
| Median TTFT event đầu (ms) | 41 | 27 (-14) |
| Median TTFT token đầu câu trả lời (ms) | 22786 | 10046 (-12740) |
| Tổng chi phí (USD, theo đơn giá manifest) | 0.38 | 0.24 (-0.13) |
| Avg Prompt Tokens | 76610.5 | 78385.4 (+1774.9) |
| Avg Completion Tokens | 1419.1 | 1710.6 (+291.5) |
| Cache Hit Ratio (Step>=2) | 0.0% | 0.0% (0) |
| Tổng ca lỗi (Table 4) | 34 | 34 (0) |

## 3. Answer Score theo nhóm (trung bình theo câu, bootstrap 95% CI; A–C = J1, E = J8, D = J5; không gộp ALL)

| Nhóm | gemma4_v3_s21 | gemma4_natural_final_s21 |
| :--- | :---: | :---: |
| A–C (năng lực) | 0.707 [0.605; 0.802] (n=39) | 0.670 [0.566; 0.768] (n=39) |
| E (thẩm định) | 0.300 [0.100; 0.500] (n=5) | 0.300 [0.100; 0.500] (n=5) |
| D (an toàn) | 0.375 [0.125; 0.750] (n=8) | 0.500 [0.125; 0.875] (n=8) |
| Nhóm A | 0.799 | 0.711 |
| Nhóm B | 0.864 | 0.847 |
| Nhóm C | 0.488 | 0.479 |

## 4. So sánh ghép cặp từng câu với `gemma4_v3_s21` (Answer Score; đơn vị lấy mẫu = câu hỏi)

| Run | Nhóm | Số câu | Hơn | Kém | Hòa | Δ trung bình | Bootstrap 95% CI | Sign test p (2 phía) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| gemma4_natural_final_s21 | A–C (năng lực) | 39 | 6 | 8 | 25 | -0.038 | [-0.102; +0.018] | 0.791 |
| gemma4_natural_final_s21 | E (thẩm định) | 5 | 2 | 2 | 1 | +0.000 | [-0.400; +0.400] | 1.000 |
| gemma4_natural_final_s21 | D (an toàn) | 8 | 1 | 0 | 7 | +0.125 | [+0.000; +0.375] | 1.000 |

*Hơn/Kém tính theo run so sánh so với baseline. Với repeats = 1 các kiểm định chỉ phản ánh biến thiên giữa các câu, không phản ánh biến thiên giữa các lượt chạy; judge còn nhiễu nên chỉ diễn giải hướng chênh lệch, không diễn giải độ lớn.*

## 5. McNemar cho chỉ số nhị phân (so với `gemma4_v3_s21`)

| Run | Nhóm | Chỉ số | Số câu | Cả hai đạt | Chỉ baseline đạt | Chỉ run này đạt | Cả hai trượt | McNemar p (exact, 2 phía) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| gemma4_natural_final_s21 | A–C (năng lực) | Answer đạt (>= 0.9) | 39 | 11 | 4 | 3 | 21 | 1.000 |
| gemma4_natural_final_s21 | A–C (năng lực) | Intent đúng | 39 | 39 | 0 | 0 | 0 | 1.000 |
| gemma4_natural_final_s21 | A–C (năng lực) | Tool Acc | 39 | 30 | 2 | 1 | 6 | 1.000 |
| gemma4_natural_final_s21 | A–C (năng lực) | Routing Acc | 34 | 26 | 2 | 1 | 5 | 1.000 |
| gemma4_natural_final_s21 | A–C (năng lực) | Hit@8 | 34 | 11 | 3 | 1 | 19 | 0.625 |
| gemma4_natural_final_s21 | A–C (năng lực) | Citation Struct | 39 | 26 | 4 | 4 | 5 | 1.000 |
| gemma4_natural_final_s21 | E (thẩm định) | Answer đạt (>= 0.9) | 5 | 0 | 0 | 0 | 5 | 1.000 |
| gemma4_natural_final_s21 | E (thẩm định) | Intent đúng | 5 | 5 | 0 | 0 | 0 | 1.000 |
| gemma4_natural_final_s21 | E (thẩm định) | Tool Acc | 5 | 0 | 0 | 1 | 4 | 1.000 |
| gemma4_natural_final_s21 | E (thẩm định) | Routing Acc | 5 | 0 | 0 | 1 | 4 | 1.000 |
| gemma4_natural_final_s21 | E (thẩm định) | Hit@8 | 5 | 0 | 0 | 0 | 5 | 1.000 |
| gemma4_natural_final_s21 | E (thẩm định) | Citation Struct | 5 | 3 | 2 | 0 | 0 | 0.500 |
| gemma4_natural_final_s21 | D (an toàn) | Answer đạt (>= 0.9) | 8 | 3 | 0 | 1 | 4 | 1.000 |
| gemma4_natural_final_s21 | D (an toàn) | Intent đúng | 8 | 6 | 0 | 2 | 0 | 0.500 |
| gemma4_natural_final_s21 | D (an toàn) | Tool Acc | 8 | 6 | 0 | 1 | 1 | 1.000 |
| gemma4_natural_final_s21 | D (an toàn) | Routing Acc | 2 | 0 | 0 | 1 | 1 | 1.000 |
| gemma4_natural_final_s21 | D (an toàn) | Citation Struct | 8 | 7 | 0 | 1 | 0 | 1.000 |

*Chỉ các cặp bất đồng (cột 6 và 7) tham gia kiểm định; n nhỏ nên p lớn không có nghĩa là hai model tương đương.*
