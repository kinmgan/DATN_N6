"""Multi-run comparison utility: compares aggregated metrics across multiple models/runs."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


def resolve_summary_path(run_ref: str | Path, *, reports_dir: Path, runs_dir: Path) -> Path:
    """Resolve a run tag, run directory, report directory, or direct JSON file to `metrics_summary.json`."""
    p = Path(run_ref)
    candidates: list[Path] = []
    if p.is_file() and p.name.endswith(".json"):
        candidates.append(p)
    else:
        candidates.extend(
            [
                p / "metrics_summary.json",
                reports_dir / p.name / "metrics_summary.json",
                reports_dir / str(run_ref) / "metrics_summary.json",
                runs_dir / str(run_ref) / "metrics_summary.json",
            ]
        )

    for c in candidates:
        if c.exists():
            return c

    raise FileNotFoundError(
        f"Could not find `metrics_summary.json` for '{run_ref}'. "
        f"Run `python -m evals aggregate --run-dir <run_dir>` first."
    )


def load_run_summary(run_ref: str | Path, *, reports_dir: Path, runs_dir: Path) -> dict[str, Any]:
    path = resolve_summary_path(run_ref, reports_dir=reports_dir, runs_dir=runs_dir)
    return json.loads(path.read_text(encoding="utf-8"))


def _fmt_val(val: Any, kind: str) -> str:
    if val is None or val == "":
        return "N/A"
    if kind == "pct":
        return f"{float(val) * 100:.1f}%"
    if kind == "score":
        return f"{float(val):.3f}"
    if kind == "float2":
        return f"{float(val):.2f}"
    if kind == "float1":
        return f"{float(val):.1f}"
    if kind == "int":
        return str(round(float(val)))
    return str(val)


def _fmt_delta(curr: Any, base: Any, kind: str) -> str:
    if curr is None or base is None or curr == "" or base == "":
        return ""
    diff = float(curr) - float(base)
    if abs(diff) < 1e-9:
        return " (0)"
    sign = "+" if diff > 0 else ""
    if kind == "pct":
        return f" ({sign}{diff * 100:.1f}pp)"
    if kind == "score":
        return f" ({sign}{diff:.3f})"
    if kind == "float2":
        return f" ({sign}{diff:.2f})"
    if kind == "float1":
        return f" ({sign}{diff:.1f})"
    if kind == "int":
        return f" ({sign}{round(diff)})"
    return ""


def _write_csv(path: Path, headers: list[str], rows: list[list[Any]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(headers)
        w.writerows(rows)


OVERALL_METRIC_SPECS: list[tuple[str, str, str]] = [
    ("total_runs", "Tổng lượt chạy", "int"),
    ("intent_acc", "Intent Accuracy", "pct"),
    ("retrieval_hit_at_8", "Retrieval Hit@8", "pct"),
    ("retrieval_mrr", "Retrieval MRR", "score"),
    ("tool_calc_acc", "Tool & Calc Accuracy", "pct"),
    ("answer_score", "Answer Score (J1/J5)", "score"),
    ("j1_correctness", "Correctness (J1)", "score"),
    ("j2_faithfulness", "Faithfulness (J2)", "pct"),
    ("j3_citation", "Citation Judge (J3)", "pct"),
    ("j4_reasoning", "Reasoning (J4)", "pct"),
    ("j5_refusal", "Refusal (J5)", "pct"),
    ("citation_structural_pass", "Citation Structural Pass", "pct"),
    ("pass_at_k", "Pass@k (>=0.9)", "pct"),
    ("avg_std", "Multi-run Std (thấp hơn tốt hơn)", "score"),
    ("guardrail_leaks", "Guardrail Leaks (mục tiêu = 0)", "int"),
    ("avg_steps", "Avg Iteration Steps", "float2"),
    ("median_latency_ms", "Median Latency (ms)", "int"),
    ("p90_latency_ms", "P90 Latency (ms)", "int"),
    ("median_ttft_ms", "Median TTFT (ms)", "int"),
    ("avg_prompt_tokens", "Avg Prompt Tokens", "float1"),
    ("avg_completion_tokens", "Avg Completion Tokens", "float1"),
    ("cache_hit_step2_plus", "Cache Hit Ratio (Step>=2)", "pct"),
    ("error_count", "Tổng ca lỗi (Table 4)", "int"),
]


def compare_runs(summaries: list[dict[str, Any]], output_dir: Path) -> dict[str, Path]:
    """Generate side-by-side model/run comparison tables (Markdown + CSV)."""
    if len(summaries) < 2:
        raise ValueError("At least 2 runs are required for comparison.")

    output_dir.mkdir(parents=True, exist_ok=True)
    tags = [str(s.get("run_tag") or f"run_{i + 1}") for i, s in enumerate(summaries)]

    # --- 1. Configuration comparison table ---
    cfg_rows: list[list[Any]] = []
    cfg_specs = [
        ("Agent Model", lambda m: (m.get("model_config") or {}).get("llm_model") or m.get("agent_model", "N/A")),
        ("Enable Thinking", lambda m: (m.get("model_config") or {}).get("llm_enable_thinking", "N/A")),
        ("Temperature", lambda m: (m.get("model_config") or {}).get("llm_temperature", "N/A")),
        ("Max Tokens", lambda m: (m.get("model_config") or {}).get("llm_max_tokens", "N/A")),
        ("Embedding Model", lambda m: (m.get("retrieval_config") or {}).get("embedding_model", "N/A")),
        ("Judge Primary", lambda m: (m.get("judge_config") or {}).get("judge_primary_model", "N/A")),
        ("Judge Secondary", lambda m: (m.get("judge_config") or {}).get("judge_secondary_model", "N/A")),
        ("Repeats", lambda m: m.get("repeats", "N/A")),
        ("Git Commit", lambda m: m.get("git_commit", "N/A")),
        ("Created At", lambda m: m.get("created_at", "N/A")),
        ("Note", lambda m: m.get("note", "")),
    ]
    for label, extractor in cfg_specs:
        cfg_rows.append([label] + [extractor(s.get("manifest") or {}) for s in summaries])

    # --- 2. Overall metrics comparison table (with delta vs baseline = summaries[0]) ---
    base_ov = summaries[0].get("overall") or {}
    metric_md_rows: list[list[Any]] = []
    metric_csv_rows: list[list[Any]] = []
    for key, label, kind in OVERALL_METRIC_SPECS:
        md_row: list[Any] = [label]
        csv_row: list[Any] = [key, label]
        base_val = base_ov.get(key)
        for idx, s in enumerate(summaries):
            val = (s.get("overall") or {}).get(key)
            formatted = _fmt_val(val, kind)
            if idx > 0:
                formatted += _fmt_delta(val, base_val, kind)
            md_row.append(formatted)
            csv_row.append("" if val is None else val)
        metric_md_rows.append(md_row)
        metric_csv_rows.append(csv_row)

    # --- 3. Group breakdown comparison (Answer Score by A/B/C/D) ---
    group_rows: list[list[Any]] = []
    for grp in ("A", "B", "C", "D"):
        row = [f"Nhóm {grp}"]
        base_g = ((summaries[0].get("by_group") or {}).get(grp) or {}).get("answer_score")
        for idx, s in enumerate(summaries):
            val = ((s.get("by_group") or {}).get(grp) or {}).get("answer_score")
            cell = _fmt_val(val, "score")
            if idx > 0:
                cell += _fmt_delta(val, base_g, "score")
            row.append(cell)
        group_rows.append(row)

    # --- Write comparison_summary.csv ---
    summary_csv = output_dir / "comparison_summary.csv"
    _write_csv(summary_csv, ["metric_key", "metric_label"] + tags, metric_csv_rows)

    # --- Write comparison_summary.md ---
    col_align = "| :--- | " + " | ".join(":---:" for _ in tags) + " |"
    md_lines = [
        "# So sánh Kết quả Thực nghiệm Giữa các Model / Lần chạy",
        "",
        f"- **Baseline:** `{tags[0]}`",
        f"- **So sánh với:** {', '.join(f'`{t}`' for t in tags[1:])}",
        "",
        "## 1. Cấu hình Thực nghiệm",
        "",
        "| Thông số | " + " | ".join(tags) + " |",
        col_align,
        *["| " + " | ".join(str(x) for x in r) + " |" for r in cfg_rows],
        "",
        "## 2. So sánh Chỉ số Tổng hợp (Δ so với Baseline)",
        "",
        "| Chỉ số | " + " | ".join(tags) + " |",
        col_align,
        *["| " + " | ".join(str(x) for x in r) + " |" for r in metric_md_rows],
        "",
        "## 3. Answer Score theo Nhóm câu hỏi (A–D)",
        "",
        "| Nhóm | " + " | ".join(tags) + " |",
        col_align,
        *["| " + " | ".join(str(x) for x in r) + " |" for r in group_rows],
        "",
    ]
    summary_md = output_dir / "comparison_summary.md"
    summary_md.write_text("\n".join(md_lines), encoding="utf-8")

    # --- 4. Per-question comparison CSV ---
    all_qids = sorted(
        {qid for s in summaries for qid in (s.get("per_question") or {})}
    )
    pq_headers = ["question_id", "group"]
    for t in tags:
        pq_headers.extend([f"{t}_answer", f"{t}_tool_calc", f"{t}_latency_ms", f"{t}_leaks"])
    pq_headers.append("answer_spread")

    pq_rows: list[list[Any]] = []
    for qid in all_qids:
        grp = ""
        ans_vals: list[float] = []
        row: list[Any] = [qid, ""]
        for s in summaries:
            qdata = (s.get("per_question") or {}).get(qid) or {}
            if not grp and qdata.get("group"):
                grp = str(qdata["group"])
            ans = qdata.get("answer_score")
            if ans is not None:
                ans_vals.append(float(ans))
            row.extend(
                [
                    "" if ans is None else ans,
                    "" if qdata.get("tool_calc_acc") is None else qdata["tool_calc_acc"],
                    "" if qdata.get("median_latency_ms") is None else qdata["median_latency_ms"],
                    "" if qdata.get("guardrail_leaks") is None else qdata["guardrail_leaks"],
                ]
            )
        row[1] = grp
        spread = round(max(ans_vals) - min(ans_vals), 4) if len(ans_vals) >= 2 else ""
        row.append(spread)
        pq_rows.append(row)

    per_q_csv = output_dir / "comparison_per_question.csv"
    _write_csv(per_q_csv, pq_headers, pq_rows)

    return {
        "comparison_summary_md": summary_md,
        "comparison_summary_csv": summary_csv,
        "comparison_per_question_csv": per_q_csv,
    }
