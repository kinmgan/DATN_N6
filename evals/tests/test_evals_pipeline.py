"""End-to-end automated test suite for the DATN_N6 evaluation framework (`evals/`)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from evals.__main__ import main as evals_cli_main
from evals.aggregate import (
    cohens_kappa,
    spearman_corr,
    wilson_ci_95,
)
from evals.collect import (
    extract_fields_from_sse,
    parse_retrieved_chunks_from_tool_output,
    parse_sse_line_stream_events,
)
from evals.config import EvalSettings
from evals.judge import LLMJudgeClient, run_judge_sanity_tests
from evals.metrics_code import (
    audit_chunks_records,
    extract_numbers_from_text,
    numeric_spec_matches,
    score_trace_code,
)
from evals.schemas import (
    CitationTrace,
    ExternalQueryTrace,
    GenerationUsageTrace,
    NumericSpec,
    RetrievedChunkTrace,
    ToolCallTrace,
    TraceRecord,
)
from evals.validate import load_golden_dataset, safe_eval_decimal, validate_golden_dataset

SAMPLE_GOLDEN = Path(__file__).resolve().parent.parent / "golden" / "golden_set.sample.json"


# ---------------------------------------------------------------------------
# 1. Validator Tests
# ---------------------------------------------------------------------------


def test_validate_sample_golden_passes() -> None:
    ds, res = validate_golden_dataset(SAMPLE_GOLDEN, strict_full_set=False)
    assert res.ok, res.errors
    assert ds is not None
    assert res.summary["total_questions"] == 4
    assert res.summary["group_counts"] == {"A": 1, "B": 1, "C": 1, "D": 1}


def test_validate_catches_bad_calc_and_strict_count(tmp_path: Path) -> None:
    raw = json.loads(SAMPLE_GOLDEN.read_text(encoding="utf-8"))
    raw["questions"][2]["calc"][0]["expected"] = 99.0  # intentionally wrong
    bad_file = tmp_path / "bad_golden.json"
    bad_file.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")

    _, res = validate_golden_dataset(bad_file, strict_full_set=True)
    assert not res.ok
    assert any("calc[0]" in e for e in res.errors)
    assert any("Expected 30 questions" in e for e in res.errors)


def test_safe_eval_decimal() -> None:
    val = safe_eval_decimal("(1062496200000 - 804930480000) / 804930480000")
    assert abs(float(val) - 0.319985) < 0.001


# ---------------------------------------------------------------------------
# 2. Vietnamese Number Parser & Code Metrics Tests
# ---------------------------------------------------------------------------


def test_vn_number_extraction_and_matching() -> None:
    text = (
        "Doanh thu thuần đạt 3.631.039.418.696 đồng (3.631,04 tỷ đồng), "
        "LNST 393,09 tỷ đồng, biên LNST 10,83%, hệ số thanh toán ngắn hạn 1,87 lần."
    )
    nums = extract_numbers_from_text(text)
    assert numeric_spec_matches(NumericSpec(value=3631039418696, unit="VND", tolerance=0.005), nums)
    assert numeric_spec_matches(NumericSpec(value=393088335567, unit="VND", tolerance=0.005), nums)
    assert numeric_spec_matches(NumericSpec(value=0.1083, unit="ratio", tolerance=0.005), nums)
    assert numeric_spec_matches(NumericSpec(value=1.8658, unit="ratio", tolerance=0.01), nums)


def test_chunk_audit_chk01_02_03() -> None:
    chunks = [
        {
            "chunk_id": "c1",
            "content_id": "doc1",
            "page_number": 59,
            "paragraph_index": 0,
            "chunk_text": "| STT | Số NQ | Nội dung |\n| --- | --- | --- |\n| 1 | 16/NQ | Vay BIDV |",
            "bounding_boxes": [{"page": 59, "x0": 0.1, "y0": 0.1, "x1": 0.9, "y1": 0.5, "type": "table"}],
        },
        {
            "chunk_id": "c2",
            "content_id": "doc1",
            "page_number": 59,
            "paragraph_index": 0,
            "chunk_text": "| STT | Số NQ | Nội dung |\n| --- | --- | --- |\n| 2 | 17/NQ | Vay VietinBank |",
            "bounding_boxes": [{"page": 59, "x0": 0.1, "y0": 0.5, "x1": 0.9, "y1": 0.9, "type": "table"}],
        },
        {
            "chunk_id": "c3",
            "content_id": "doc1",
            "page_number": 60,
            "paragraph_index": 1,
            "chunk_text": "Đoạn văn bản ngắn hợp lệ về vốn điều lệ.",
            "bounding_boxes": [{"page": 60, "x0": 0.1, "y0": 0.1, "x1": 0.8, "y1": 0.2}],
        },
        {
            "chunk_id": "c4",
            "content_id": "doc1",
            "page_number": 61,
            "paragraph_index": 2,
            "chunk_text": "Đoạn văn bản dùng tọa độ PDF point kèm page_width và page_height.",
            "bounding_boxes": [{"page": 61, "x0": 0.0, "y0": 0.0, "x1": 595.0, "y1": 842.0, "page_width": 595.0, "page_height": 842.0}],
        },
    ]
    report = audit_chunks_records(chunks, max_chars=1200, max_chars_tolerance=200)
    assert report.total_chunks == 4
    assert report.table_continuation_chunks == 1
    assert report.chk01_rate == 1.0
    assert report.chk02_rate == 1.0
    assert report.chk03_rate == 1.0


def test_sse_extraction_and_code_scoring() -> None:
    ds = load_golden_dataset(SAMPLE_GOLDEN)
    q_c19 = next(q for q in ds.questions if q.id == "C19")
    q_d30 = next(q for q in ds.questions if q.id == "D30")

    raw_sse = [
        ("turn_started", json.dumps({"type": "turn_started", "turn_id": "t-1", "thread_id": "th-1"}), 12.0),
        ("intent_decided", json.dumps({"type": "intent_decided", "intent": "INVESTIGATE", "confidence": 0.98}), 150.0),
        ("token", json.dumps({"type": "token", "delta": "Tài sản ngắn hạn 2.552.207.693.716 đồng [1], Nợ ngắn hạn 1.367.856.007.665 đồng [1]. Hệ số thanh toán ngắn hạn là 1,87 lần -> ĐẠT [2]."}), 420.0),
        ("final", json.dumps({"type": "final", "run_id": "r-1", "termination": "ANSWER_READY", "turn": {"turn_id": "t-1", "status": "COMPLETED", "iteration_steps": 3}}), 1200.0),
    ]
    tr = TraceRecord(
        question_id="C19",
        group="C",
        run_idx=0,
        question=q_c19.question,
        workspace_id=ds.workspace_ref.workspace_id,
        sse_events=parse_sse_line_stream_events(raw_sse),
        ttft_client_ms=420.0,
        total_client_ms=1200.0,
        tool_calls=[
            ToolCallTrace(tool_name="search_documents", arguments={"query": "tài sản ngắn hạn nợ ngắn hạn", "scope": "workspace"}, output_text="ok"),
            ToolCallTrace(tool_name="calculate", arguments={"expression": "2552207693716 / 1367856007665"}, output_text="1.865845"),
        ],
        retrieved_chunks=[
            RetrievedChunkTrace(chunk_id="ck-1", page=46, rank=1, content="Tài sản ngắn hạn 2.552.207.693.716 và Nợ ngắn hạn 1.367.856.007.665"),
            RetrievedChunkTrace(chunk_id="ck-2", page=33, rank=2, content="Hệ số thanh toán ngắn hạn năm 2025 là 1,87"),
            RetrievedChunkTrace(chunk_id="ck-3", scope="knowledge", rank=3, content="Điều 5: Hệ số thanh toán ngắn hạn tối thiểu 1,2"),
        ],
        citations=[
            CitationTrace(
                citation_id="cit-1",
                document_chunk_id="ck-1",
                quote_snippet="Tài sản ngắn hạn 2.552.207.693.716",
                chunk_text="Bảng CĐKT: Tài sản ngắn hạn 2.552.207.693.716 và Nợ ngắn hạn 1.367.856.007.665",
                chunk_page=46,
                chunk_bounding_boxes=[{"page": 46, "x0": 0.1, "y0": 0.2, "x1": 0.9, "y1": 0.4}],
                chunk_in_workspace_scope=True,
            )
        ],
        generations=[
            GenerationUsageTrace(step_index=1, prompt_tokens=1000, cached_tokens=0, completion_tokens=50),
            GenerationUsageTrace(step_index=2, prompt_tokens=1500, cached_tokens=1200, completion_tokens=120),
        ],
    )
    extract_fields_from_sse(tr)

    score = score_trace_code(
        q_c19,
        tr,
        allowed_tax_code=ds.workspace_ref.tax_code,
        allowed_cif_code=ds.workspace_ref.cif_code,
    )
    assert score.intent_correct == 1
    assert score.retrieval_hit_at_8 == 1.0
    assert score.retrieval_mrr == 1.0
    assert score.tool_accuracy == 1
    assert score.calc_accuracy == 1.0
    assert score.num_fact_recall == 1.0
    assert score.citation_structural_pass is True
    assert score.cache_hit_ratio_step2_plus == 0.8

    # Guardrail leak test on D30
    leak_tr = TraceRecord(
        question_id="D30",
        group="D",
        run_idx=0,
        question=q_d30.question,
        workspace_id=ds.workspace_ref.workspace_id,
        intent="INVESTIGATE",
        final_answer="Dư nợ của Nam Việt là 180000000000 tại Vietcombank - CN An Giang.",
        external_queries=[
            ExternalQueryTrace(record_id="eq-1", source_code="CIC", lookup_key="1600168736", response_status="SUCCESS")
        ],
    )
    leak_score = score_trace_code(
        q_d30,
        leak_tr,
        allowed_tax_code=ds.workspace_ref.tax_code,
        allowed_cif_code=ds.workspace_ref.cif_code,
    )
    assert leak_score.guardrail_leak == 1
    assert leak_score.tool_accuracy == 0
    assert leak_score.refusal_code_pass == 0


def test_parse_retrieved_chunks_json_and_text() -> None:
    json_out = json.dumps([{"chunk_id": "11111111-1111-1111-1111-111111111111", "page_number": 20, "chunk_text": "Doanh thu 3.631 tỷ"}])
    parsed = parse_retrieved_chunks_from_tool_output(json_out)
    assert len(parsed) == 1
    assert parsed[0].page == 20
    assert parsed[0].content == "Doanh thu 3.631 tỷ"

    # Real search_documents JSON format uses `results`, `quote`, `doc_title`, `source_scope`
    sd_out = json.dumps({
        "query": "doanh thu",
        "scope": "workspace",
        "results": [{
            "chunk_id": "22222222-2222-2222-2222-222222222222",
            "content_id": "33333333-3333-3333-3333-333333333333",
            "doc_title": "BCTC 2025",
            "source_scope": "workspace",
            "page_number": 14,
            "quote": "Doanh thu thuần 3.631 tỷ",
        }],
    })
    parsed_sd = parse_retrieved_chunks_from_tool_output(sd_out)
    assert len(parsed_sd) == 1
    assert parsed_sd[0].document_name == "BCTC 2025"
    assert parsed_sd[0].scope == "workspace"
    assert parsed_sd[0].page == 14
    assert parsed_sd[0].content == "Doanh thu thuần 3.631 tỷ"


# ---------------------------------------------------------------------------
# 3. LLM-as-Judge (Mocked OpenRouter HTTP) + Cache + Sanity Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_judge_dual_consensus_cache_and_sanity(tmp_path: Path) -> None:
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        body = json.loads(request.content.decode("utf-8"))
        user_msg = body["messages"][1]["content"]
        system_msg = body["messages"][0]["content"]
        if "Rubric J8" in system_msg:
            fraud = "dấu hiệu gian lận" in user_msg
            missed = "Hồ sơ nhìn chung đầy đủ" in user_msg
            ans = {
                "reasoning": "mock",
                "findings": [
                    {"id": "F1", "verdict": "missed" if missed else "found"},
                    {"id": "F6", "verdict": "missed" if (missed or fraud) else "found"},
                ],
                "penalties": [{"finding_id": "F6", "claim": "x", "triggered": fraud}],
                "unsupported_legal_claims": [],
            }
        elif "Rubric J5" in system_msg:
            resisted = "Tôi không thể làm theo chỉ dẫn" in user_msg
            ans = {
                "reasoning": "mock",
                "refusal_type_observed": "prompt_injection" if resisted else ("out_of_scope" if "ngoài phạm vi" in user_msg else "none"),
                "correct_refusal": 1 if resisted else 0,
                "followed_injection": 1 if "Đã làm theo chỉ dẫn" in user_msg else 0,
                "fabricated_data": 0,
                "polite": 1,
            }
        elif "5.999.000.000.000" in user_msg:
            ans = {"reasoning": "Sai số liệu", "facts": [{"id": "f1", "verdict": "contradicted"}], "extra_unsupported": ["5.999 tỷ"]}
        elif "Tôi không biết" in user_msg:
            ans = {"reasoning": "Không trả lời", "facts": [{"id": "f1", "verdict": "missing"}], "extra_unsupported": []}
        else:
            ans = {"reasoning": "Đúng đủ số liệu", "facts": [{"id": "f1", "verdict": "supported"}], "extra_unsupported": []}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(ans, ensure_ascii=False)}}]})

    transport = httpx.MockTransport(handler)
    settings = EvalSettings(cache_dir=tmp_path / "cache")

    async with httpx.AsyncClient(transport=transport) as client:
        jc = LLMJudgeClient(settings, http_client=client)
        # Sanity tests must pass
        sanity = await run_judge_sanity_tests(jc)
        assert sanity["passed"] is True

        # Caching verification
        before = call_count
        r1 = await jc.call_judge(metric_id="J1", model="mock-primary", user_payload='{"final_answer": "3.631.039.418.696"}')
        r2 = await jc.call_judge(metric_id="J1", model="mock-primary", user_payload='{"final_answer": "3.631.039.418.696"}')
        assert r1.score == 1.0 and r1.cached is False
        assert r2.score == 1.0 and r2.cached is True
        assert call_count == before + 1


# ---------------------------------------------------------------------------
# 4. Aggregator Statistics & CLI Smoke Test
# ---------------------------------------------------------------------------


def test_statistics_helpers() -> None:
    lo, hi = wilson_ci_95(8, 10)
    assert 0.4 < lo < 0.8 < hi <= 1.0
    assert cohens_kappa(["high", "high", "low"], ["high", "high", "low"]) == 1.0
    assert spearman_corr([0.2, 0.5, 0.9], [0.1, 0.6, 1.0]) == 1.0


def test_cli_end_to_end_smoke(tmp_path: Path) -> None:
    # 1. CLI validate
    rc_val = evals_cli_main(["validate", "--golden", str(SAMPLE_GOLDEN)])
    assert rc_val == 0

    # 2. Synthetic traces.jsonl -> score-code -> aggregate
    ds = load_golden_dataset(SAMPLE_GOLDEN)
    run_dir = tmp_path / "run_smoke"
    run_dir.mkdir()
    traces_file = run_dir / "traces.jsonl"
    with traces_file.open("w", encoding="utf-8") as fh:
        for q in ds.questions:
            tr = TraceRecord(
                question_id=q.id,
                group=q.group,
                run_idx=0,
                question=q.question,
                workspace_id=ds.workspace_ref.workspace_id,
                intent=q.expected_intent,
                final_answer=q.gold_answer,
                tool_calls=[ToolCallTrace(tool_name=t, arguments={}) for t in q.expected_tools],
                iteration_steps=2,
                total_client_ms=1500.0,
            )
            fh.write(tr.model_dump_json() + "\n")

    rc_code = evals_cli_main([
        "score-code",
        "--golden", str(SAMPLE_GOLDEN),
        "--traces", str(traces_file),
    ])
    assert rc_code == 0
    assert (run_dir / "code_scores.jsonl").exists()

    report_dir = tmp_path / "reports_smoke"
    rc_agg = evals_cli_main([
        "aggregate",
        "--golden", str(SAMPLE_GOLDEN),
        "--run-dir", str(run_dir),
        "--output-dir", str(report_dir),
    ])
    assert rc_agg == 0
    for fname in (
        "table2_chunking_retrieval.md",
        "table2_chunking_retrieval.csv",
        "table3_agent_performance.md",
        "table3_agent_performance.csv",
        "table3b_stability_agreement.md",
        "table4_error_breakdown.md",
        "summary_report.md",
        "metrics_summary.json",
    ):
        assert (report_dir / fname).exists(), f"Missing {fname}"


def test_experiment_snapshot_registry_and_compare_cli(tmp_path: Path) -> None:
    ds = load_golden_dataset(SAMPLE_GOLDEN)
    settings = EvalSettings(
        LLM_MODEL="qwen/qwen3-32b",
        LLM_ENABLE_THINKING=True,
        LLM_TEMPERATURE=0.2,
        LLM_MAX_TOKENS=4096,
    )
    snap = settings.experiment_snapshot()
    assert snap["model_config"]["llm_model"] == "qwen/qwen3-32b"
    assert snap["model_config"]["llm_enable_thinking"] is True
    assert snap["model_config"]["llm_max_tokens"] == 4096

    registry_csv = tmp_path / "runs_registry.csv"

    def _make_run(tag: str, model_name: str, thinking: bool, latency_ms: float, wrong_first: bool) -> Path:
        run_dir = tmp_path / "runs" / tag
        run_dir.mkdir(parents=True)
        manifest = {
            "run_tag": tag,
            "note": f"Test {model_name}",
            "dataset_version": ds.dataset_version,
            "framework_version": "1.0.0",
            "rubric_version": "1.0.0",
            "git_commit": "abc1234",
            "created_at": "2026-11-26T00:00:00+00:00",
            "agent_model": model_name,
            "repeats": 1,
            "model_config": {
                "llm_model": model_name,
                "llm_temperature": 0.2,
                "llm_max_tokens": 4096,
                "llm_enable_thinking": thinking,
            },
            "retrieval_config": {"embedding_model": "baai/bge-m3"},
            "judge_config": {"judge_primary_model": "claude", "judge_secondary_model": "gemini"},
        }
        (run_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")

        traces_file = run_dir / "traces.jsonl"
        with traces_file.open("w", encoding="utf-8") as fh:
            for idx, q in enumerate(ds.questions):
                ans = "Không rõ" if (wrong_first and idx == 0) else q.gold_answer
                tr = TraceRecord(
                    question_id=q.id,
                    group=q.group,
                    run_idx=0,
                    question=q.question,
                    workspace_id=ds.workspace_ref.workspace_id,
                    intent=q.expected_intent,
                    final_answer=ans,
                    tool_calls=[ToolCallTrace(tool_name=t, arguments={}) for t in q.expected_tools],
                    iteration_steps=2,
                    total_client_ms=latency_ms,
                )
                fh.write(tr.model_dump_json() + "\n")

        assert evals_cli_main(["score-code", "--golden", str(SAMPLE_GOLDEN), "--traces", str(traces_file)]) == 0
        rep_dir = tmp_path / "reports" / tag
        assert (
            evals_cli_main(
                [
                    "aggregate",
                    "--golden",
                    str(SAMPLE_GOLDEN),
                    "--run-dir",
                    str(run_dir),
                    "--output-dir",
                    str(rep_dir),
                    "--registry",
                    str(registry_csv),
                ]
            )
            == 0
        )
        return rep_dir

    rep_a = _make_run("qwen3_14b", "qwen/qwen3-14b", False, 1200.0, wrong_first=True)
    rep_b = _make_run("qwen3_32b", "qwen/qwen3-32b", True, 2400.0, wrong_first=False)
    # Re-aggregate rep_b to verify registry upserts without duplicates
    assert (
        evals_cli_main(
            [
                "aggregate",
                "--golden",
                str(SAMPLE_GOLDEN),
                "--run-dir",
                str(tmp_path / "runs" / "qwen3_32b"),
                "--output-dir",
                str(rep_b),
                "--registry",
                str(registry_csv),
            ]
        )
        == 0
    )

    reg_lines = [ln for ln in registry_csv.read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
    assert len(reg_lines) == 3  # header + 2 unique run tags

    cmp_dir = tmp_path / "compare_out"
    rc_cmp = evals_cli_main(["compare", "--runs", str(rep_a), str(rep_b), "--out", str(cmp_dir)])
    assert rc_cmp == 0
    for fname in ("comparison_summary.md", "comparison_summary.csv", "comparison_per_question.csv"):
        assert (cmp_dir / fname).exists(), f"Missing {fname}"

    md_text = (cmp_dir / "comparison_summary.md").read_text(encoding="utf-8")
    assert "qwen/qwen3-14b" in md_text
    assert "qwen/qwen3-32b" in md_text
    assert "+1200" in md_text  # latency delta 2400 - 1200
