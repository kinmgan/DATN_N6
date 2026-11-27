# Phân tích & So sánh: `qwen/qwen3-14b` vs. `google/gemma-4-26b-a4b-it`

- **Ngày lập:** 2026-11-26
- **Baseline hiện tại:** `qwen3_base` (`qwen/qwen3-14b`) — tham chiếu [qwen3_base_issues.md](file:///c:/Users/ngant/DATN_N6/evals/problem/qwen3_base_issues.md) & [summary_report.md](file:///c:/Users/ngant/DATN_N6/evals/reports/qwen3_base/summary_report.md)
- **Model đối thủ lựa chọn:** `google/gemma-4-26b-a4b-it` (Google DeepMind — Open-Weight, Apache 2.0)

---

## 1. So sánh Thông số Kỹ thuật & Khả năng Self-Host

| Tiêu chí | `qwen/qwen3-14b` (Baseline) | `google/gemma-4-26b-a4b-it` (Đối thủ) |
| :--- | :--- | :--- |
| **Nhà phát triển / License** | Alibaba Qwen / Apache 2.0 | Google DeepMind / Apache 2.0 |
| **Kiến trúc** | Dense **14.8B** (kích hoạt toàn bộ 14.8B/token) | MoE **25.2B** tổng / chỉ **3.8B active**/token |
| **Context Length** | 40,960 tokens | **262,144 tokens** (gấp 6.4×) |
| **Modality** | Text → Text | Text + Image + Video → Text (Multimodal) |
| **Self-Host VRAM (ước lượng)** | ~10–12 GB (INT4) / ~18 GB (FP8) / ~30 GB (BF16) → **1× GPU 24GB** | ~16–18 GB (INT4) / ~28 GB (FP8) / ~52 GB (BF16) → **1× GPU 24GB (INT4)** hoặc **1× 48GB (FP8)** |
| **Tốc độ suy luận (Self-host)** | Trung bình (14.8B dense) | **Nhanh hơn đáng kể** (chỉ tính toán 3.8B/token) |
| **OpenRouter API: Tools & JSON** | Có (`tools`, `response_format`, `reasoning`) | Có (`tools`, `response_format`, `structured_outputs`, `reasoning`) — **đã smoke-test PASS** (`tool_ok=2.7s`, `json_ok=1.0s`) |
| **Prompt Caching (OpenRouter)** | Không có `input_cache_read` (`Cache Hit = 0.0%`) | **Có hỗ trợ** (`input_cache_read = $0.0425/1M`) |
| **Chi phí OpenRouter (In / Out)** | `$0.12` / `$0.24` per 1M tokens | **`$0.0765`** / `$0.255` per 1M tokens (rẻ hơn ~36% input) |

---

## 2. Phân tích trên các Vấn đề thực tế của `qwen3_base`

Đối chiếu trực tiếp 5 nhóm vấn đề đã ghi nhận của `qwen3_base` ([qwen3_base_issues.md](file:///c:/Users/ngant/DATN_N6/evals/problem/qwen3_base_issues.md)):

| Vấn đề (`qwen3_base`) | Thực trạng ở `qwen3-14b` | Kỳ vọng khi chạy `gemma-4-26b-a4b-it` | Mức độ ảnh hưởng của Model |
| :--- | :--- | :--- | :---: |
| **P0 — Retrieval trượt (`5.0%` Hit@8)** | Chiếm **68–73%** tổng lỗi; `search_documents` trượt trang/bảng BCTC | Có thể cải thiện nhẹ chất lượng câu truy vấn do model sinh, nhưng **không tự giải quyết được P0** nếu chưa tối ưu hybrid search/rerank/metadata filter | Thấp–TB (lỗi chính ở tầng Retrieval) |
| **P1 — Gọi tool `calculate` (`10–25%` nhóm C)** | Hay tự tính nhẩm hoặc truyền sai schema `variables` / viết chữ tiếng Việt vào biểu thức | **Kỳ vọng cải thiện rõ** nhờ khả năng tuân thủ `tools` + `structured_outputs` chặt hơn; cần đối chiếu xem có còn tự tính nhẩm không | **Cao** |
| **P2 — Citation `quote_snippet` (`46.7–63.3%`)** | Hay tóm tắt hoặc format lại JSON thay vì trích nguyên văn | **Kỳ vọng ổn định hơn** nhờ khả năng bám hướng dẫn (instruction following) tốt, vẫn nên giữ prompt siết trích nguyên văn | **Trung bình–Cao** |
| **P3 — IntentGate (`76.7–93.3%`)** | Nhầm câu biên nhóm D (`D26`, `D29`) và một số câu nhóm B | **Kỳ vọng cải thiện**; smoke-test phân loại Intent JSON trả về chính xác trong `1.0s` | **Trung bình–Cao** |
| **P4 — Latency & Cache (`~40s` median, `0%` cache)** | Chậm (`P90 ~75s`), `Cache Hit = 0.0%` | **Lợi thế rõ nhất của Gemma 4**: MoE 3.8B active cho latency thấp hơn nhiều + OpenRouter hỗ trợ `input_cache_read` | **Rất cao** |

---

## 3. Rủi ro cần theo dõi khi Benchmark `gemma-4-26b-a4b-it`

1. **Tiếng Việt tài chính – ngân hàng:** Qwen3 thường có lợi thế nhẹ về từ vựng kế toán/tài chính Việt–Trung (BCTC, thuyết minh, Thông tư NHNN). Cần theo dõi sát `J1` (Correctness), `J2` (Faithfulness) và `num_fact_recall` ở nhóm A/C.
2. **Chế độ `reasoning` mặc định:** `gemma-4-26b-a4b-it` hỗ trợ `reasoning` giống Qwen3; cần để cấu hình tương đương (`temp=0.2`, `max_tokens=2048`, cùng trạng thái thinking) để so sánh công bằng với `qwen3_base`.
3. **Biến nhiễu từ P0:** Vì `RET-ALL = 5.0%` đang là nút thắt cổ chai lớn nhất ở tầng Retrieval, nên chạy 1 lượt `gemma4_base` trên **cùng codebase hiện tại** để so sánh 1-1 công bằng với `qwen3_base` trước, sau đó mới áp dụng các bản vá P0–P3 cho cả hai model.

---

## 4. Cấu hình & Lệnh chạy đối chứng nhanh

Đổi `LLM_MODEL` trong [backend/.env](file:///c:/Users/ngant/DATN_N6/backend/.env#L38):
```env
LLM_MODEL=google/gemma-4-26b-a4b-it
```

Chạy đánh giá và so sánh trực tiếp với `qwen3_base`:
```powershell
$PY = ".\backend\.venv\Scripts\python.exe"
& $PY -m evals run --golden evals/golden/golden_set.json --repeats 1 --tag gemma4_base --note "Gemma-4-26B-A4B-IT baseline"
& $PY -m evals score-code --golden evals/golden/golden_set.json --traces evals/runs/gemma4_base/traces.jsonl
& $PY -m evals judge --golden evals/golden/golden_set.json --traces evals/runs/gemma4_base/traces.jsonl
& $PY -m evals aggregate --golden evals/golden/golden_set.json --run-dir evals/runs/gemma4_base
& $PY -m evals compare --runs qwen3_base gemma4_base --out evals/reports/compare_qwen3_vs_gemma4
```
