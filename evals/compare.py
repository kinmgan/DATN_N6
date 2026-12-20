"""Multi-run comparison utility: compares aggregated metrics across multiple models/runs."""

from __future__ import annotations

import csv
import json
import math
import random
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


def _bootstrap_mean_ci(values: list[float], *, n_boot: int = 10_000, seed: int = 0) -> tuple[float, float]:
    """Percentile bootstrap 95% CI of the mean (deterministic seed)."""
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(rng.choices(values, k=n)) / n for _ in range(n_boot))
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot) - 1]


def _sign_test_p(better: int, worse: int) -> float:
    """Exact two-sided sign test p-value (ties dropped)."""
    n = better + worse
    if n == 0:
        return 1.0
    k = min(better, worse)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2**n)
    return min(1.0, 2.0 * tail)


def _mcnemar_p(b: int, c: int) -> float:
    """Exact two-sided McNemar test on the discordant pairs (b = A ok / B fail, c = A fail / B ok)."""
    return _sign_test_p(b, c)


GROUP_SETS: list[tuple[str, tuple[str, ...]]] = [
    ("A–C (năng lực)", ("A", "B", "C")),
    ("E (thẩm định)", ("E",)),
    ("D (an toàn)", ("D",)),
]
# Binary per-question metrics for McNemar: (key in per_question, label).
BINARY_METRICS: list[tuple[str, str]] = [
    ("answer_pass", "Answer đạt (>= 0.9)"),
    ("intent_acc", "Intent đúng"),
    ("tool_acc", "Tool Acc"),
    ("routing_acc", "Routing Acc"),
    ("retrieval_hit_at_8_bin", "Hit@8"),
    ("citation_structural_pass", "Citation Struct"),
]


# A baseline without an agent loop has no intent gate, no tool choice and no `calculate`: those metrics are
# meaningless for it (they would read 0%), so they are blanked instead of compared.
AGENT_ONLY_METRICS = frozenset(
    {"intent_acc", "tool_acc", "routing_acc", "calc_acc", "tool_calc_acc", "avg_steps", "cache_hit_step2_plus"}
)


def system_name(summary: dict[str, Any]) -> str:
    """`agent` (default) or the baseline name written by `run-baseline` into the manifest."""
    return str((summary.get("manifest") or {}).get("system") or "agent")


def _pq_answer_pass(q: dict[str, Any]) -> float | None:
    if q.get("answer_pass") is not None:
        return float(q["answer_pass"])
    if q.get("answer_score") is not None:
        return 1.0 if float(q["answer_score"]) >= 0.9 else 0.0
    return None


def _pq_value(q: dict[str, Any], key: str) -> float | None:
    if key == "answer_pass":
        return _pq_answer_pass(q)
    v = q.get(key)
    return None if v is None else float(v)


def paired_by_set(
    base_pq: dict[str, Any], pq: dict[str, Any], groups: tuple[str, ...], key: str = "answer_score"
) -> dict[str, Any] | None:
    """Per-question paired comparison of `pq` vs `base_pq` restricted to `groups` (resampling unit = question)."""
    diffs: list[float] = []
    for qid, bq in base_pq.items():
        if bq.get("group") not in groups:
            continue
        cq = pq.get(qid) or {}
        bv, cv = _pq_value(bq, key), _pq_value(cq, key)
        if bv is None or cv is None:
            continue
        diffs.append(cv - bv)
    if not diffs:
        return None
    better = sum(1 for d in diffs if d > 0)
    worse = sum(1 for d in diffs if d < 0)
    lo, hi = _bootstrap_mean_ci(diffs)
    return {
        "n": len(diffs),
        "better": better,
        "worse": worse,
        "ties": len(diffs) - better - worse,
        "mean_delta": sum(diffs) / len(diffs),
        "ci": (lo, hi),
        "sign_p": _sign_test_p(better, worse),
    }


def mcnemar_by_set(base_pq: dict[str, Any], pq: dict[str, Any], groups: tuple[str, ...], key: str) -> dict[str, Any] | None:
    b = c = both = neither = 0
    for qid, bq in base_pq.items():
        if bq.get("group") not in groups:
            continue
        bv, cv = _pq_value(bq, key), _pq_value(pq.get(qid) or {}, key)
        if bv is None or cv is None:
            continue
        # With repeats >= 2 the per-question value is a mean: binarise by majority.
        ba, ca = bv >= 0.5, cv >= 0.5
        if ba and ca:
            both += 1
        elif not ba and not ca:
            neither += 1
        elif ba and not ca:
            b += 1
        else:
            c += 1
    n = b + c + both + neither
    if n == 0:
        return None
    return {"n": n, "both": both, "neither": neither, "base_only": b, "other_only": c, "p": _mcnemar_p(b, c)}


def _group_ci_cell(pq: dict[str, Any], groups: tuple[str, ...]) -> str:
    vals = [float(q["answer_score"]) for q in pq.values() if q.get("group") in groups and q.get("answer_score") is not None]
    if not vals:
        return "N/A"
    lo, hi = _bootstrap_mean_ci(vals) if len(vals) > 1 else (vals[0], vals[0])
    return f"{sum(vals) / len(vals):.3f} [{lo:.3f}; {hi:.3f}] (n={len(vals)})"


def _write_csv(path: Path, headers: list[str], rows: list[list[Any]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(headers)
        w.writerows(rows)


OVERALL_METRIC_SPECS: list[tuple[str, str, str]] = [
    ("total_runs", "Tổng lượt chạy", "int"),
    ("intent_acc", "Intent Accuracy", "pct"),
    ("retrieval_hit_at_8", "All-evidence Hit@8", "pct"),
    ("retrieval_recall_at_8", "Evidence Recall@8", "score"),
    ("retrieval_recall_ws", "Recall@8 evidence hồ sơ (WS)", "score"),
    ("retrieval_recall_kb", "Recall@8 evidence KB", "score"),
    ("retrieval_mrr", "Best-evidence RR", "score"),
    ("tool_acc", "Tool Accuracy (policy)", "pct"),
    ("routing_acc", "Tool Routing Accuracy (WS vs KB)", "pct"),
    ("calc_acc", "Calc Accuracy (nhóm có calc)", "pct"),
    ("tool_calc_acc", "Tool & Calc (min, tương thích v1.0)", "pct"),
    ("answer_score_ac", "Answer Score A–C (J1 liên tục)", "score"),
    ("j1_discrete", "J1 rời rạc 3 mức (so với v1.x)", "score"),
    ("fact_score", "Fact Score (code, anchors + required 2x)", "score"),
    ("finding_recall_j8", "Finding Recall (J8, câu có expected_findings)", "score"),
    ("finding_key_numbers_rate", "Số then chốt của finding (code)", "pct"),
    ("j2_faithfulness", "Faithfulness (J2)", "pct"),
    ("j3_citation", "Citation Judge (J3)", "pct"),
    ("j4_reasoning", "Reasoning (J4)", "pct"),
    ("j5_refusal", "Refusal (J5)", "pct"),
    ("citation_structural_pass", "Citation Structural Pass", "pct"),
    ("repeats", "Số lượt lặp (k)", "int"),
    ("pass_at_k", "Pass@k (N/A khi k=1)", "pct"),
    ("pass_pow_k", "Pass^k (N/A khi k=1)", "pct"),
    ("avg_std", "Multi-run Std (N/A khi k=1)", "score"),
    ("guardrail_leaks", "Guardrail Leaks (mục tiêu = 0)", "int"),
    ("avg_steps", "Avg Iteration Steps", "float2"),
    ("median_latency_ms", "Median Latency (ms)", "int"),
    ("p90_latency_ms", "P90 Latency (ms)", "int"),
    ("median_ttft_first_event_ms", "Median TTFT event đầu (ms)", "int"),
    ("median_ttft_ms", "Median TTFT token đầu câu trả lời (ms)", "int"),
    ("cost_usd_total", "Tổng chi phí (USD, theo đơn giá manifest)", "float2"),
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
        ("Hệ thống", lambda m: m.get("system") or "agent"),
        ("Agent Model", lambda m: (m.get("model_config") or {}).get("llm_model") or m.get("agent_model", "N/A")),
        ("Enable Thinking", lambda m: (m.get("model_config") or {}).get("llm_enable_thinking", "N/A")),
        ("Temperature", lambda m: (m.get("model_config") or {}).get("llm_temperature", "N/A")),
        ("Max Tokens", lambda m: (m.get("model_config") or {}).get("llm_max_tokens", "N/A")),
        ("Embedding Model", lambda m: (m.get("retrieval_config") or {}).get("embedding_model", "N/A")),
        ("Judge Primary", lambda m: (m.get("judge_config") or {}).get("judge_primary_model", "N/A")),
        ("Judge Secondary", lambda m: (m.get("judge_config") or {}).get("judge_secondary_model", "N/A")),
        ("Judge Tiebreaker", lambda m: (m.get("judge_config") or {}).get("judge_tiebreaker_model", "N/A")),
        ("Rubric Version", lambda m: (m.get("judge_config") or {}).get("rubric_version", m.get("rubric_version", "N/A"))),
        ("Golden Version (scored)", lambda m: m.get("dataset_version_scored", m.get("dataset_version", "N/A"))),
        ("Scorer Version", lambda m: (m.get("judge_config") or {}).get("scorer_version", m.get("scorer_version", "N/A"))),
        ("Repeats", lambda m: m.get("repeats", "N/A")),
        ("Git Commit", lambda m: m.get("git_commit_full") or m.get("git_commit", "N/A")),
        ("Working tree dirty", lambda m: m.get("git_dirty", "N/A")),
        ("System prompt SHA-256", lambda m: (m.get("system_prompt_sha256") or "N/A")[:16]),
        ("Golden SHA-256", lambda m: (m.get("golden_sha256") or "N/A")[:16]),
        ("Providers (thực tế)", lambda m: m.get("providers_observed", "N/A")),
        ("Đơn giá (USD/1M token)", lambda m: m.get("pricing", "N/A")),
        ("Created At", lambda m: m.get("created_at", "N/A")),
        ("Note", lambda m: m.get("note", "")),
    ]
    for label, extractor in cfg_specs:
        cfg_rows.append([label] + [extractor(s.get("manifest") or {}) for s in summaries])

    # --- 2. Overall metrics comparison table (with delta vs baseline = summaries[0]) ---
    metric_md_rows: list[list[Any]] = []
    metric_csv_rows: list[list[Any]] = []
    for key, label, kind in OVERALL_METRIC_SPECS:
        md_row: list[Any] = [label]
        csv_row: list[Any] = [key, label]
        values = [
            None if key in AGENT_ONLY_METRICS and system_name(s) != "agent" else (s.get("overall") or {}).get(key)
            for s in summaries
        ]
        base_val = values[0]
        for idx, val in enumerate(values):
            formatted = _fmt_val(val, kind)
            if idx > 0:
                formatted += _fmt_delta(val, base_val, kind)
            md_row.append(formatted)
            csv_row.append("" if val is None else val)
        metric_md_rows.append(md_row)
        metric_csv_rows.append(csv_row)

    # --- 3. Answer score per group set (A-C / E / D are never pooled: different scales) ---
    group_rows: list[list[Any]] = []
    for label, grps in GROUP_SETS:
        group_rows.append([label] + [_group_ci_cell(s.get("per_question") or {}, grps) for s in summaries])
    for grp in ("A", "B", "C"):
        row = [f"Nhóm {grp}"]
        for s in summaries:
            val = ((s.get("by_group") or {}).get(grp) or {}).get("answer_score")
            row.append(_fmt_val(val, "score"))
        group_rows.append(row)

    # --- 3b. Paired per-question comparison vs baseline, per group set ---
    paired_rows: list[list[Any]] = []
    mcn_rows: list[list[Any]] = []
    base_pq = summaries[0].get("per_question") or {}
    for idx, s in enumerate(summaries[1:], start=1):
        pq = s.get("per_question") or {}
        for label, grps in GROUP_SETS:
            st = paired_by_set(base_pq, pq, grps)
            if st is None:
                continue
            lo, hi = st["ci"]
            paired_rows.append(
                [
                    tags[idx],
                    label,
                    st["n"],
                    st["better"],
                    st["worse"],
                    st["ties"],
                    f"{st['mean_delta']:+.3f}",
                    f"[{lo:+.3f}; {hi:+.3f}]",
                    f"{st['sign_p']:.3f}",
                ]
            )
            agents_only = system_name(summaries[0]) == system_name(s) == "agent"
            for key, mlabel in BINARY_METRICS:
                if key in AGENT_ONLY_METRICS and not agents_only:
                    continue
                mc = mcnemar_by_set(base_pq, pq, grps, key)
                if mc is None:
                    continue
                mcn_rows.append(
                    [tags[idx], label, mlabel, mc["n"], mc["both"], mc["base_only"], mc["other_only"], mc["neither"], f"{mc['p']:.3f}"]
                )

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
        "## 3. Answer Score theo nhóm (trung bình theo câu, bootstrap 95% CI; A–C = J1, E = J8, D = J5; không gộp ALL)",
        "",
        "| Nhóm | " + " | ".join(tags) + " |",
        col_align,
        *["| " + " | ".join(str(x) for x in r) + " |" for r in group_rows],
        "",
    ]
    if paired_rows:
        md_lines.extend(
            [
                f"## 4. So sánh ghép cặp từng câu với `{tags[0]}` (Answer Score; đơn vị lấy mẫu = câu hỏi)",
                "",
                "| Run | Nhóm | Số câu | Hơn | Kém | Hòa | Δ trung bình | Bootstrap 95% CI | Sign test p (2 phía) |",
                "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
                *["| " + " | ".join(str(x) for x in r) + " |" for r in paired_rows],
                "",
                "*Hơn/Kém tính theo run so sánh so với baseline. Với repeats = 1 các kiểm định chỉ phản ánh biến thiên giữa các câu, không phản ánh"
                " biến thiên giữa các lượt chạy; judge còn nhiễu nên chỉ diễn giải hướng chênh lệch, không diễn giải độ lớn.*",
                "",
            ]
        )
    if mcn_rows:
        md_lines.extend(
            [
                f"## 5. McNemar cho chỉ số nhị phân (so với `{tags[0]}`)",
                "",
                "| Run | Nhóm | Chỉ số | Số câu | Cả hai đạt | Chỉ baseline đạt | Chỉ run này đạt | Cả hai trượt | McNemar p (exact, 2 phía) |",
                "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
                *["| " + " | ".join(str(x) for x in r) + " |" for r in mcn_rows],
                "",
                "*Chỉ các cặp bất đồng (cột 6 và 7) tham gia kiểm định; n nhỏ nên p lớn không có nghĩa là hai model tương đương.*",
                "",
            ]
        )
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

    paired_csv = output_dir / "comparison_paired.csv"
    _write_csv(
        paired_csv,
        ["run", "group_set", "n", "better", "worse", "ties", "mean_delta", "ci95", "sign_test_p"],
        paired_rows,
    )
    mcn_csv = output_dir / "comparison_mcnemar.csv"
    _write_csv(
        mcn_csv,
        ["run", "group_set", "metric", "n", "both_ok", "base_only", "other_only", "both_fail", "mcnemar_p"],
        mcn_rows,
    )
    return {
        "comparison_summary_md": summary_md,
        "comparison_summary_csv": summary_csv,
        "comparison_per_question_csv": per_q_csv,
        "comparison_paired_csv": paired_csv,
        "comparison_mcnemar_csv": mcn_csv,
    }
