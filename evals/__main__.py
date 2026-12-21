"""Unified CLI for the DATN_N6 AI Evaluation Framework (`python -m evals <command>`)."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from evals import RUBRIC_VERSION, SCORER_VERSION
from evals.aggregate import aggregate_reports
from evals.compare import compare_runs, load_run_summary
from evals.config import EvalSettings, get_eval_settings
from evals.judge import LLMJudgeClient, judge_single_trace, run_judge_sanity_tests
from evals.metrics_code import (
    document_content_id_map,
    load_evidence_corpora,
    run_chunk_audit_db,
    score_trace_code,
)
from evals.runner import run_evaluation_suite
from evals.schemas import (
    ChunkAuditReport,
    CodeScoreRecord,
    JudgeScoreRecord,
    TraceRecord,
)
from evals.validate import (
    load_golden_dataset,
    validate_golden_dataset,
    verify_evidence_against_db,
)


def _read_jsonl(path: Path, model_cls):
    items = []
    if not path.exists():
        return items
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            items.append(model_cls.model_validate_json(line))
    return items


async def _cmd_validate(args: argparse.Namespace, settings: EvalSettings) -> int:
    golden_path = Path(args.golden) if args.golden else settings.golden_path
    dataset, res = validate_golden_dataset(golden_path, strict_full_set=args.strict)
    if dataset is not None and args.check_db:
        try:
            await verify_evidence_against_db(dataset, settings, res, strict=args.strict)
        except Exception as exc:
            res.add_warning(f"Skipped DB evidence check ({exc})")

    print(json.dumps(res.summary, ensure_ascii=False, indent=2))
    if res.warnings:
        print(f"\n[WARNINGS: {len(res.warnings)}]")
        for w in res.warnings:
            print(f"  - {w}")
    if res.errors:
        print(f"\n[ERRORS: {len(res.errors)}]")
        for e in res.errors:
            print(f"  - {e}")
        return 1
    print("\n[OK] Golden dataset validation passed.")
    return 0


async def _cmd_chunk_audit(args: argparse.Namespace, settings: EvalSettings) -> int:
    golden_path = Path(args.golden) if args.golden else settings.golden_path
    dataset = load_golden_dataset(golden_path)
    report = await run_chunk_audit_db(dataset, settings)
    out_path = Path(args.output) if args.output else (settings.reports_dir / "chunk_audit.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    print(report.model_dump_json(indent=2))
    print(f"\n[OK] Saved chunk audit report to {out_path}")
    return 0


async def _cmd_run(args: argparse.Namespace, settings: EvalSettings) -> int:
    golden_path = Path(args.golden) if args.golden else settings.golden_path
    dataset = load_golden_dataset(golden_path)
    q_ids = [x.strip() for x in args.ids.split(",") if x.strip()] if args.ids else None
    out_dir = await run_evaluation_suite(
        dataset,
        settings,
        repeats=args.repeats,
        question_ids=q_ids,
        run_tag=args.tag,
        note=args.note,
        skip_db=args.skip_db,
    )
    print(f"\n[OK] Stage 1 complete. Traces saved to: {out_dir / 'traces.jsonl'}")
    return 0


async def _cmd_run_baseline(args: argparse.Namespace, settings: EvalSettings) -> int:
    from evals.baseline_rag import run_baseline_suite

    dataset = load_golden_dataset(Path(args.golden) if args.golden else settings.golden_path)
    q_ids = [x.strip() for x in args.ids.split(",") if x.strip()] if args.ids else None
    out_dir = await run_baseline_suite(
        dataset, settings, repeats=args.repeats, question_ids=q_ids, run_tag=args.tag, note=args.note
    )
    print(f"\n[OK] Baseline complete. Traces saved to: {out_dir / 'traces.jsonl'}")
    return 0


async def _cmd_score_code(args: argparse.Namespace, settings: EvalSettings) -> int:
    golden_path = Path(args.golden) if args.golden else settings.golden_path
    dataset = load_golden_dataset(golden_path)
    q_map = {q.id: q for q in dataset.questions}
    traces_path = Path(args.traces)
    traces = _read_jsonl(traces_path, TraceRecord)
    out_path = Path(args.output) if args.output else traces_path.parent / "code_scores.jsonl"

    doc_cids = document_content_id_map(dataset)
    pricing = None
    manifest_file = traces_path.parent / "manifest.json"
    if manifest_file.exists():
        try:
            pricing = (json.loads(manifest_file.read_text(encoding="utf-8")) or {}).get("pricing")
        except (OSError, json.JSONDecodeError):
            pricing = None
    count = 0
    with out_path.open("w", encoding="utf-8") as fh:
        for tr in traces:
            q = q_map.get(tr.question_id)
            if not q:
                continue
            score = score_trace_code(
                q,
                tr,
                allowed_tax_code=dataset.workspace_ref.tax_code,
                allowed_cif_code=dataset.workspace_ref.cif_code,
                doc_content_ids=doc_cids,
                legacy_single_tool=dataset.legacy_single_tool,
                scorer_version=args.scorer_version,
                pricing=pricing,
            )
            fh.write(score.model_dump_json() + "\n")
            count += 1

    print(f"[OK] Scored {count} traces -> {out_path}")
    return 0


async def _cmd_judge(args: argparse.Namespace, settings: EvalSettings) -> int:
    judge_client = LLMJudgeClient(settings)
    if args.sanity_test:
        res = await run_judge_sanity_tests(judge_client)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["passed"] else 1

    golden_path = Path(args.golden) if args.golden else settings.golden_path
    dataset = load_golden_dataset(golden_path)
    q_map = {q.id: q for q in dataset.questions}
    traces_path = Path(args.traces)
    traces = _read_jsonl(traces_path, TraceRecord)
    code_path = Path(args.code_scores) if args.code_scores else traces_path.parent / "code_scores.jsonl"
    code_map = {(c.question_id, c.run_idx): c for c in _read_jsonl(code_path, CodeScoreRecord)}
    out_path = Path(args.output) if args.output else traces_path.parent / "judge_scores.jsonl"

    sem = asyncio.Semaphore(max(1, settings.judge_concurrency))

    async def _eval_one(tr: TraceRecord) -> JudgeScoreRecord | None:
        q = q_map.get(tr.question_id)
        if not q:
            return None
        async with sem:
            return await judge_single_trace(
                judge_client,
                q,
                tr,
                code_map.get((tr.question_id, tr.run_idx)),
                single_judge_only=args.single_judge,
            )

    results = await asyncio.gather(*[_eval_one(t) for t in traces])
    count = 0
    ok_calls = 0
    err_calls = 0
    cached_calls = 0
    first_error: str | None = None
    with out_path.open("w", encoding="utf-8") as fh:
        for r in results:
            if r is not None:
                fh.write(r.model_dump_json() + "\n")
                count += 1
                for cons in (
                    r.j1_correctness,
                    r.j2_faithfulness,
                    r.j3_citation,
                    r.j4_reasoning,
                    r.j5_refusal,
                    r.j6_retrieval,
                    r.j7_root_cause,
                    r.j8_finding_recall,
                ):
                    if cons is None:
                        continue
                    for single in (cons.primary, cons.secondary, cons.tiebreaker):
                        if single is None:
                            continue
                        if single.error:
                            err_calls += 1
                            if first_error is None:
                                first_error = f"[{single.judge_model}/{single.metric_id}] {single.error}"
                        else:
                            ok_calls += 1
                            if single.cached:
                                cached_calls += 1

    print(
        f"[{'WARN' if err_calls else 'OK'}] Judged {count} traces -> {out_path} "
        f"(calls: {ok_calls} ok, {err_calls} errors, {cached_calls} cached)"
    )
    if first_error:
        print(f"  First error: {first_error}")

    # Persist actual judge models used into manifest.json if present
    manifest_path = traces_path.parent / "manifest.json"
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["judge_config"] = {
                "judge_primary_model": settings.judge_primary_model,
                "judge_secondary_model": None if args.single_judge else settings.judge_secondary_model,
                "judge_tiebreaker_model": None if args.single_judge else (settings.judge_tiebreaker_model or None),
                "single_judge": bool(args.single_judge),
                "rubric_version": RUBRIC_VERSION,
                "scorer_version": SCORER_VERSION,
            }
            manifest["dataset_version_scored"] = dataset.dataset_version
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[WARN] Could not update manifest judge_config ({exc})")
    return 0


async def _cmd_aggregate(args: argparse.Namespace, settings: EvalSettings) -> int:
    golden_path = Path(args.golden) if args.golden else settings.golden_path
    dataset = load_golden_dataset(golden_path)
    run_dir = Path(args.run_dir)
    code_scores = _read_jsonl(run_dir / "code_scores.jsonl", CodeScoreRecord)
    judge_scores = _read_jsonl(run_dir / "judge_scores.jsonl", JudgeScoreRecord)

    chunk_audit: ChunkAuditReport | None = None
    chunk_path = Path(args.chunk_audit) if args.chunk_audit else (settings.reports_dir / "chunk_audit.json")
    if chunk_path.exists():
        chunk_audit = ChunkAuditReport.model_validate_json(chunk_path.read_text(encoding="utf-8"))

    manifest = None
    manifest_path = run_dir / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    out_dir = Path(args.output_dir) if args.output_dir else (settings.reports_dir / run_dir.name)
    registry_path: Path | None = None
    if not args.no_registry:
        if args.registry:
            registry_path = Path(args.registry)
        elif not args.output_dir:
            registry_path = settings.reports_dir / "runs_registry.csv"

    # Per-document OCR + chunk corpora for Table 4 Layer 1/2 attribution (skipped gracefully if offline)
    ocr_by_cid: dict[str, str] | None = None
    chunks_by_cid: dict[str, str] | None = None
    if not args.no_corpora:
        try:
            ocr_by_cid, chunks_by_cid = await load_evidence_corpora(dataset, settings)
            print(f"[INFO] Table 4 corpora: OCR for {len(ocr_by_cid)} docs, chunks for {len(chunks_by_cid)} docs")
        except Exception as exc:
            print(f"[WARN] Could not load OCR/chunk corpora for Table 4 ({type(exc).__name__}: {exc})")
        ocr_by_cid = ocr_by_cid or None
        chunks_by_cid = chunks_by_cid or None

    files = aggregate_reports(
        dataset=dataset,
        code_scores=code_scores,
        judge_scores=judge_scores,
        output_dir=out_dir,
        chunk_audit=chunk_audit,
        manifest=manifest,
        ocr_corpus_norm=ocr_by_cid,
        db_chunks_norm=chunks_by_cid,
        run_tag=run_dir.name,
        registry_path=registry_path,
    )
    print("[OK] Generated evaluation reports:")
    for k, p in files.items():
        print(f"  - {k}: {p}")
    return 0


async def _cmd_compare(args: argparse.Namespace, settings: EvalSettings) -> int:
    summaries = [
        load_run_summary(r, reports_dir=settings.reports_dir, runs_dir=settings.runs_dir)
        for r in args.runs
    ]
    default_name = "compare_" + datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    out_dir = Path(args.output_dir) if args.output_dir else (settings.reports_dir / default_name)
    files = compare_runs(summaries, out_dir)
    print("[OK] Generated multi-run comparison reports:")
    for k, p in files.items():
        print(f"  - {k}: {p}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m evals", description="DATN_N6 AI Evaluation Framework")
    sub = p.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate golden_set.json schema, IDs, tools, and calc expressions")
    p_val.add_argument("--golden", help="Path to golden_set.json")
    p_val.add_argument("--strict", action="store_true", help="Require exact 30 questions (A=8, B=7, C=10, D=5)")
    p_val.add_argument("--check-db", action="store_true", help="Verify gold_evidence strings against PostgreSQL document_chunks")

    p_chk = sub.add_parser("chunk-audit", help="Run CHK-01..03 chunking audit on PostgreSQL document_chunks")
    p_chk.add_argument("--golden", help="Path to golden_set.json")
    p_chk.add_argument("--output", help="Output path for chunk_audit.json")

    p_run = sub.add_parser("run", help="Stage 1: Run golden questions against live backend SSE API")
    p_run.add_argument("--golden", help="Path to golden_set.json")
    p_run.add_argument("--repeats", type=int, default=3, help="Repeats per question (default: 3)")
    p_run.add_argument("--ids", help="Comma-separated subset of question IDs (e.g. A01,C19,D30)")
    p_run.add_argument("--tag", help="Custom run folder tag under evals/runs/")
    p_run.add_argument("--note", help="Optional experiment note saved into manifest.json")
    p_run.add_argument("--skip-db", action="store_true", help="Skip PostgreSQL enrichment")

    p_base = sub.add_parser("run-baseline", help="Stage 1 (baseline): one-round RAG with the agent's own retrieval, no agent loop")
    p_base.add_argument("--golden", help="Path to golden_set.json")
    p_base.add_argument("--repeats", type=int, default=1, help="Repeats per question (default: 1)")
    p_base.add_argument("--ids", help="Comma-separated subset of question IDs (e.g. A01,C19,E52)")
    p_base.add_argument("--tag", help="Run folder tag under evals/runs/ (must not exist yet)")
    p_base.add_argument("--note", help="Optional experiment note saved into manifest.json")

    p_code = sub.add_parser("score-code", help="Stage 2: Compute deterministic code metrics from traces.jsonl")
    p_code.add_argument("--traces", required=True, help="Path to traces.jsonl")
    p_code.add_argument("--golden", help="Path to golden_set.json")
    p_code.add_argument("--output", help="Output path for code_scores.jsonl")
    p_code.add_argument(
        "--scorer-version", default=SCORER_VERSION, choices=["2.2", "2.1", "2.0", "1.1"],
        help=(
            "2.1 = 2.0 + dash-insensitive evidence/keywords/anchors and extra aliases; 2.2 = 2.1 + calc_accuracy reads only calculate results (default); "
            "2.0 = precision-aware anchored numeric facts (re-score old runs as reported); "
            "1.1 = legacy relative tolerance"
        ),
    )

    p_judge = sub.add_parser("judge", help="Stage 3: Run LLM-as-Judge (J1..J6) or --sanity-test")
    p_judge.add_argument("--traces", help="Path to traces.jsonl")
    p_judge.add_argument("--code-scores", help="Path to code_scores.jsonl")
    p_judge.add_argument("--golden", help="Path to golden_set.json")
    p_judge.add_argument("--output", help="Output path for judge_scores.jsonl")
    p_judge.add_argument("--single-judge", action="store_true", help="Use only primary judge model")
    p_judge.add_argument("--sanity-test", action="store_true", help="Run automated J1 negative-control sanity tests")

    p_agg = sub.add_parser("aggregate", help="Stage 4: Generate Tables 2, 3, 3b, 4 (.md + .csv) and metrics_summary.json")
    p_agg.add_argument("--run-dir", required=True, help="Run directory containing code_scores.jsonl (and judge_scores.jsonl)")
    p_agg.add_argument("--golden", help="Path to golden_set.json")
    p_agg.add_argument("--chunk-audit", help="Path to chunk_audit.json")
    p_agg.add_argument("--output-dir", help="Output directory for generated reports")
    p_agg.add_argument("--registry", help="Optional path to runs_registry.csv to upsert run summary")
    p_agg.add_argument("--no-registry", action="store_true", help="Skip updating runs_registry.csv")
    p_agg.add_argument(
        "--no-corpora",
        action="store_true",
        help="Skip loading OCR (MinIO) / document_chunks (PostgreSQL) corpora for Table 4 Layer 1/2",
    )

    p_cmp = sub.add_parser("compare", help="Compare aggregated metrics across 2 or more runs/models")
    p_cmp.add_argument("--runs", nargs="+", required=True, help="Run tags, run dirs, or report dirs (first is baseline)")
    p_cmp.add_argument("--output-dir", "--out", dest="output_dir", help="Output directory for comparison tables")

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = get_eval_settings()

    dispatch = {
        "validate": _cmd_validate,
        "chunk-audit": _cmd_chunk_audit,
        "run": _cmd_run,
        "run-baseline": _cmd_run_baseline,
        "score-code": _cmd_score_code,
        "judge": _cmd_judge,
        "aggregate": _cmd_aggregate,
        "compare": _cmd_compare,
    }
    return asyncio.run(dispatch[args.command](args, settings))


if __name__ == "__main__":
    sys.exit(main())
