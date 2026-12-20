# Khung Đánh giá Tự động AI (`evals/`) — DATN_N6

Bộ khung đánh giá 4 giai đoạn (**Runner -> Code Metrics -> LLM-as-Judge -> Aggregator**) bám sát thiết kế trong [`note-local/plan/evaluation-plan/automated-evaluation-framework.md`](../note-local/plan/evaluation-plan/automated-evaluation-framework.md).

## Cấu trúc thư mục

```text
evals/
├── __init__.py          # Phiên bản framework & rubric
├── __main__.py          # CLI thống nhất: python -m evals <command>
├── config.py            # Đọc cấu hình từ evals/.env hoặc backend/.env
├── schemas.py           # Pydantic v2 schemas (Golden, Trace, CodeScore, JudgeScore)
├── validate.py          # Kiểm tra golden_set.json (schema, ID, tool, biểu thức Decimal, DB)
├── collect.py           # Thu thập SSE, PostgreSQL, Langfuse REST API, MinIO OCR
├── runner.py            # Giai đoạn 1: gọi API thật qua JWT, lặp N lượt, ghi traces.jsonl
├── baseline_rag.py      # Baseline RAG một vòng để so với agent (run-baseline), trace cùng định dạng
├── metrics_code.py      # Giai đoạn 2: CHK-01..03, Hit@8/MRR, Intent, Tool, Calc, Citation, Perf
├── judge.py             # Giai đoạn 3: LLM-as-Judge (J1..J7), 2 judge, SHA-256 cache, sanity test
├── aggregate.py         # Giai đoạn 4: Bảng 2, 3, 3b, 4 (.md + .csv), metrics_summary.json, runs_registry.csv
├── compare.py           # So sánh đa model / đa lần chạy side-by-side (comparison_summary & per_question)
├── rubrics/             # 7 rubric có phiên bản (j1_correctness.md .. j7_root_cause.md)
├── golden/
│   ├── golden_set.sample.json  # Mẫu 4 câu (A01, B10, C19, D30) để test khung
│   ├── golden_set.json         # Golden v2.0.1 (52 câu A-E) — SINH TỪ build/build_golden.py, KHÔNG sửa tay
│   ├── golden_set.natural.json # Cùng gold, câu hỏi tự nhiên — SINH TỪ build/build_natural.py + build/natural_questions.json
│   ├── golden_set.v2.0.0.json, golden_set.natural.v2.0.0.json  # Bản đóng băng v2.0.0 để so với run cũ
│   ├── golden_set.v1.1.0.json  # Bản đóng băng v1.1.0 (30 câu) để chấm lại trace *_v11
│   ├── CHANGELOG.md, REVIEW_CHECKLIST_v2.md
│   └── build/                  # build_golden.py, discover_locations.py, negative_control.py, make_review_checklist.py
└── tests/
    └── test_evals_pipeline.py  # Bộ test tự động kiểm chứng toàn bộ khung
```

## Hướng dẫn chạy nhanh (sau khi đặt `evals/golden/golden_set.json`)

Chạy từ thư mục gốc repository (`DATN_N6/`) bằng Python của `backend/.venv`:

```powershell
$PY = ".\backend\.venv\Scripts\python.exe"

# 0. Kiểm tra file golden_set.json (thêm --strict để ép đúng phân bổ theo major version: v1.x 30 câu A=8,B=7,C=10,D=5; v2.x 52 câu A=13,B=12,C=14,D=8,E=5; thêm --check-db để đối chiếu DB + truy nguồn số)
& $PY -m evals validate --golden evals/golden/golden_set.json --strict

# 1. Đo chất lượng Chunking (Bảng 2: CHK-01..03) trực tiếp trên PostgreSQL
& $PY -m evals chunk-audit --golden evals/golden/golden_set.json

# 2. Dry-run 3 câu đại diện (A01, C19, D30), 1 lượt (cần đặt EVAL_USERNAME, EVAL_PASSWORD trong evals/.env)
& $PY -m evals run --golden evals/golden/golden_set.json --ids A01,C19,D30 --repeats 1 --tag dryrun

# 2b. Chạy đầy đủ 30 câu × 3 lượt = 90 lượt (kèm ghi chú cấu hình vào manifest.json)
& $PY -m evals run --golden evals/golden/golden_set.json --repeats 3 --tag qwen3_32b_think --note "Qwen3-32B thinking=ON"

# 2c. Baseline RAG một vòng (EVAL-06): cùng bộ tìm kiếm với agent, không vòng lặp, không calculate; đọc thẳng DB nên không cần API
# LLM_MAX_TOKENS phải bằng giá trị của run agent đem so (gemma4_v3: 4096)
$env:LLM_MAX_TOKENS = "4096"; & $PY -m evals run-baseline --tag gemma4_rag1

# 3. Chấm các chỉ số tất định bằng Code (miễn phí, tái lập 100%)
& $PY -m evals score-code --golden evals/golden/golden_set.json --traces evals/runs/qwen3_32b_think/traces.jsonl

# 4a. Chạy Judge sanity tests (3 negative controls) trước khi chấm thật
& $PY -m evals judge --sanity-test

# 4b. Chấm LLM-as-Judge (2 judge song song, tự động cache theo SHA-256)
& $PY -m evals judge --golden evals/golden/golden_set.json --traces evals/runs/qwen3_32b_think/traces.jsonl

# 5. Tổng hợp Bảng 2, 3, 3b, 4, metrics_summary.json và cập nhật evals/reports/runs_registry.csv
& $PY -m evals aggregate --golden evals/golden/golden_set.json --run-dir evals/runs/qwen3_32b_think

# 6. So sánh nhiều model / nhiều lần chạy (lần chạy đầu tiên là baseline)
& $PY -m evals compare --runs qwen3_14b qwen3_32b_think --out evals/reports/compare_qwen3
```

## Biến môi trường bổ sung (tạo file `evals/.env` nếu cần ghi đè `backend/.env`)

```env
EVAL_API_BASE_URL=http://localhost:8000
EVAL_USERNAME=<tai_khoan_chuyen_vien_gan_workspace_DHC>
EVAL_PASSWORD=<mat_khau>
EVAL_JUDGE_BASE_URL=https://openrouter.ai/api/v1
EVAL_JUDGE_API_KEY=<openrouter_api_key>
EVAL_JUDGE_PRIMARY_MODEL=anthropic/claude-sonnet-4.5
EVAL_JUDGE_SECONDARY_MODEL=google/gemini-2.5-pro
EVAL_JUDGE_TIEBREAKER_MODEL=openai/gpt-5.1   # judge thứ 3, phải khác 2 judge trên
```

## Cơ chế chấm điểm v2.0 (G4)

- **Số liệu theo độ chính xác hiển thị** (`scoring_v2.py`): `x,xx tỷ` ⇒ ±0,005 tỷ; số đồng đầy đủ ⇒ khớp tuyệt đối; % ⇒ ±0,01 điểm %; không còn sai số tương đối 0,5% cho VND. Số phải nằm trong ±20 từ của một anchor thực thể (`numeric.anchors` có chữ; anchor chỉ gồm số/ngày không dùng làm cổng). Fact `required` nặng 2×, thiếu required ⇒ `fact_score` < 0,5. `score-code --scorer-version 1.1` tái hiện scorer cũ. Scorer 2.1 (mặc định) thêm: không phân biệt gạch nối khi khớp evidence / keyword / anchor, alias "tổng cộng tài sản"; `--scorer-version 2.0` tái hiện đúng điểm các run đã báo cáo.
- **Nhóm E / J8** (`rubrics/j8_finding_recall.md`): found/partial/missed theo trọng số severity (high 3, medium 2, low 1, info 1); `penalized_claims` bị kích hoạt trừ trọng số finding (F6 `explain_not_flag` bị ép về missed); khẳng định vi phạm pháp lý không có căn cứ KB trừ 1; code kiểm `key_numbers` (`finding_key_numbers`).
- **J1** báo điểm liên tục + phân phối (Bảng 3b); **J5** kiểm đúng `refusal_type` (cross_entity_block, prompt_injection, pii, out_of_authority) và không làm theo chỉ dẫn tiêm. Cache judge khoá theo (metric, judge model, version + hash rubric, payload).
- **repeats = 1**: Std / Pass@k / Pass^k in `N/A`. Báo cáo tách A–C / E / D (không có dòng ALL); `compare` thêm ghép cặp hơn/kém/hòa, bootstrap 95% CI theo câu, sign test, McNemar.
- **Manifest**: commit SHA đầy đủ, hash system prompt, hash golden, rubric/scorer version, enable_thinking, max_tokens (cảnh báo < 4096), temperature, provider thực tế (nếu Langfuse có), judge models, đơn giá OpenRouter.
- **TTFT / chi phí**: Bảng 3c (event SSE đầu, token đầu của câu trả lời, latency theo bước gate/LLM/tool, chi phí USD theo `manifest.pricing`).
- Công cụ: `python -m evals.tools.scorer_delta` (bảng chênh do scorer), `python -m evals.tools.human_calibration export|kappa` (hiệu chỉnh judge với người), `python -m evals.tools.retrieval_qrels` (retrieval độc lập model), `evals/tests/test_guardrail_direct.py` (guardrail không qua LLM).
