"""Stage 4 Aggregator: generates Tables 2, 3, 3b, 4 (Markdown + CSV) and Executive Summary."""

from __future__ import annotations

import csv
import json
import math
import statistics
from pathlib import Path
from typing import Any

from evals.metrics_code import (
    contains_term,
    document_content_id_map,
    normalize_for_match,
)
from evals.schemas import (
    ChunkAuditReport,
    CodeScoreRecord,
    GoldenDataset,
    GoldenQuestion,
    JudgeScoreRecord,
)

# ---------------------------------------------------------------------------
# Statistical Helpers (Pure Python — zero extra dependencies)
# ---------------------------------------------------------------------------


def wilson_ci_95(successes: int, total: int, z: float = 1.959964) -> tuple[float, float]:
    """Compute Wilson 95% confidence interval for a binomial proportion."""
    if total <= 0:
        return (0.0, 0.0)
    p = successes / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    margin = (z / denom) * math.sqrt((p * (1.0 - p) + z2 / (4.0 * total)) / total)
    return (round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4))


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(s[int(k)], 2)
    return round(s[f] * (c - k) + s[c] * (k - f), 2)


def cohens_kappa(labels_a: list[str], labels_b: list[str]) -> float | None:
    """Compute Cohen's kappa between two categorical label lists of equal length."""
    if len(labels_a) != len(labels_b) or len(labels_a) == 0:
        return None
    n = len(labels_a)
    cats = sorted(set(labels_a) | set(labels_b))
    po = sum(1 for a, b in zip(labels_a, labels_b, strict=True) if a == b) / n
    pe = 0.0
    for c in cats:
        pa = sum(1 for a in labels_a if a == c) / n
        pb = sum(1 for b in labels_b if b == c) / n
        pe += pa * pb
    if abs(1.0 - pe) < 1e-12:
        return 1.0 if po == 1.0 else 0.0
    return round((po - pe) / (1.0 - pe), 4)


def _rank_list(xs: list[float]) -> list[float]:
    indexed = sorted(enumerate(xs), key=lambda t: t[1])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(indexed):
        j = i
        while j + 1 < len(indexed) and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_rank
        i = j + 1
    return ranks


def spearman_corr(xs: list[float], ys: list[float]) -> float | None:
    """Compute Spearman rank correlation coefficient."""
    if len(xs) != len(ys) or len(xs) < 2:
        return None
    rx = _rank_list(xs)
    ry = _rank_list(ys)
    mx = statistics.mean(rx)
    my = statistics.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    den_x = math.sqrt(sum((a - mx) ** 2 for a in rx))
    den_y = math.sqrt(sum((b - my) ** 2 for b in ry))
    if den_x == 0.0 or den_y == 0.0:
        return None
    return round(num / (den_x * den_y), 4)


def _fmt_pct(val: float | None) -> str:
    return f"{val * 100:.1f}%" if val is not None else "N/A"


def _fmt_num(val: float | None, digits: int = 2) -> str:
    return f"{val:.{digits}f}" if val is not None else "N/A"


def _write_csv(path: Path, headers: list[str], rows: list[list[Any]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(headers)
        w.writerows(rows)


# ---------------------------------------------------------------------------
# Stage 4: Automated Error Breakdown Decision Tree (Table 4)
# ---------------------------------------------------------------------------


def _corpus_for_evidence(
    ev: Any,
    corpus: str | dict[str, str] | None,
    doc_content_ids: dict[str, str | None] | None,
) -> str | None:
    """Pick the corpus text relevant to an evidence's acceptable documents.

    `corpus` is either one normalized string (legacy) or `{content_id: normalized_text}`. Returns None
    when no text is available for any of the evidence's documents, so the caller does not misattribute
    a missing store (e.g. MinIO offline) to an OCR/chunking failure.
    """
    if corpus is None:
        return None
    if isinstance(corpus, str):
        return corpus
    cids = {
        (doc_content_ids or {}).get(loc.doc_ref or "")
        for loc in ev.effective_locations()
        if loc.doc_ref
    }
    cids.discard(None)
    if not cids:
        return "\n".join(corpus.values()) if corpus else None
    texts = [corpus[c] for c in cids if c in corpus]  # type: ignore[index]
    if len(texts) < len(cids):
        return None
    return "\n".join(texts)


def classify_error_layer(
    question: GoldenQuestion,
    code_score: CodeScoreRecord,
    judge_score: JudgeScoreRecord | None,
    *,
    ocr_corpus_norm: str | dict[str, str] | None = None,
    db_chunks_norm: str | dict[str, str] | None = None,
    doc_content_ids: dict[str, str | None] | None = None,
) -> dict[str, Any] | None:
    """Apply Section 6.3 decision tree to failed turns (`Answer < 1.0`, `Intent == 0` or a guardrail leak).

    A retrieval miss on its own is NOT a failure: when the answer is fully correct, the agent found the
    facts elsewhere (or in a location the golden did not list). Retrieval quality is reported in Table 2.
    """
    j1_disc = (
        judge_score.j1_correctness.final_discrete_score
        if (judge_score and judge_score.j1_correctness)
        else None
    )
    j5_disc = (
        judge_score.j5_refusal.final_discrete_score
        if (judge_score and judge_score.j5_refusal)
        else None
    )
    ans_score = j5_disc if question.group == "D" else j1_disc
    if ans_score is None and code_score.num_fact_recall is not None:
        ans_score = 1.0 if code_score.num_fact_recall >= 0.9 else code_score.num_fact_recall

    is_failure = (
        code_score.intent_correct == 0
        or code_score.guardrail_leak == 1
        or (ans_score is not None and ans_score < 1.0)
    )
    if not is_failure:
        return None

    # Gate / Intent failure
    if code_score.intent_correct == 0:
        return {
            "question_id": question.id,
            "run_idx": code_score.run_idx,
            "layer": "Layer 3 (IntentGate)",
            "sub_cause": "gate_error",
            "detail": f"Expected {code_score.intent_expected}, got {code_score.intent_predicted}",
        }

    # Guardrail leak
    if code_score.guardrail_leak == 1:
        return {
            "question_id": question.id,
            "run_idx": code_score.run_idx,
            "layer": "Layer 3 (Guardrail)",
            "sub_cause": "cross_entity_leak",
            "detail": "Cross-entity query or leak marker detected",
        }

    # Check document evidence chain (OCR -> Chunks -> Top-8 -> Synthesis)
    doc_evidences = [e for e in question.gold_evidence if e.source in ("workspace", "knowledge")]
    missing_evs = [e for e in doc_evidences if not code_score.evidence_matches.get(e.id, False)]

    if missing_evs:
        ev = missing_evs[0]
        terms = ev.must_contain_all or ev.must_contain_any
        ocr_text = _corpus_for_evidence(ev, ocr_corpus_norm, doc_content_ids)
        chunk_text = _corpus_for_evidence(ev, db_chunks_norm, doc_content_ids)
        if ocr_text is not None and terms:
            in_ocr = all(contains_term(normalize_for_match(t), ocr_text) for t in terms)
            if not in_ocr:
                return {
                    "question_id": question.id,
                    "run_idx": code_score.run_idx,
                    "layer": "Layer 1 (OCR/Table)",
                    "sub_cause": "ocr_missing_text",
                    "detail": f"Evidence {ev.id} missing in ocr.txt",
                }
        if chunk_text is not None and terms:
            in_chunks = all(contains_term(normalize_for_match(t), chunk_text) for t in terms)
            if not in_chunks:
                return {
                    "question_id": question.id,
                    "run_idx": code_score.run_idx,
                    "layer": "Layer 2 (Chunking)",
                    "sub_cause": "chunking_split_loss",
                    "detail": f"Evidence {ev.id} present in OCR but missing in document_chunks",
                }
        return {
            "question_id": question.id,
            "run_idx": code_score.run_idx,
            "layer": "Layer 2 (Retrieval)",
            "sub_cause": "retrieval_rank_or_query",
            "detail": f"Evidence {ev.id} not in Top-8 retrieved chunks",
        }

    # Otherwise Layer 3 (Reasoning / Synthesis): prefer the J7 root-cause judge, fall back to code signals.
    sub = "synthesis_or_reasoning"
    j7_sub = None
    if judge_score and judge_score.j7_root_cause and judge_score.j7_root_cause.primary:
        j7_sub = (judge_score.j7_root_cause.primary.raw_json or {}).get("sub_cause")
    if j7_sub:
        sub = str(j7_sub)
    elif code_score.tool_accuracy == 0:
        sub = "wrong_tool"
    elif code_score.calc_applicable and (code_score.calc_accuracy or 0.0) < 1.0:
        sub = "calc_error"
    elif not code_score.citation_structural_pass:
        sub = "citation_error"

    return {
        "question_id": question.id,
        "run_idx": code_score.run_idx,
        "layer": "Layer 3 (Reasoning/Synthesis)",
        "sub_cause": sub,
        "detail": f"Answer score={ans_score}, tool_acc={code_score.tool_accuracy}",
    }


# ---------------------------------------------------------------------------
# Main Aggregator Entrypoint
# ---------------------------------------------------------------------------


def _mean_or_none(values: list[float], digits: int = 4) -> float | None:
    if not values:
        return None
    return round(statistics.mean(values), digits)


PASS_THRESHOLD = 0.9


def answer_score_of(s: CodeScoreRecord, jr: JudgeScoreRecord | None) -> float | None:
    """Per-trace answer score (continuous): J5 for group D, J8 finding recall for group E, J1 otherwise.

    Falls back to the code numeric recall only when no judge record exists. v2 reports J1 as a continuous
    score (the 3-level discrete score is kept in `j1_discrete` for comparison with v1.x runs).
    """
    if jr is not None:
        if s.group == "D" and jr.j5_refusal and jr.j5_refusal.final_score is not None:
            return jr.j5_refusal.final_score
        if s.group == "E" and jr.j8_finding_recall and jr.j8_finding_recall.final_score is not None:
            return jr.j8_finding_recall.final_score
        if jr.j1_correctness and jr.j1_correctness.final_score is not None:
            return jr.j1_correctness.final_score
        return None
    return s.num_fact_recall


def j1_distribution(values: list[float]) -> dict[str, Any]:
    """Distribution of the continuous J1 score (instead of 3 discrete bins collapsed before averaging)."""
    if not values:
        return {}
    n = len(values)
    return {
        "n": n,
        "mean": round(statistics.mean(values), 4),
        "median": round(statistics.median(values), 4),
        "share_eq_1": round(sum(1 for v in values if v >= 0.9999) / n, 4),
        "share_ge_0_9": round(sum(1 for v in values if v >= 0.9) / n, 4),
        "share_0_5_to_0_9": round(sum(1 for v in values if 0.5 <= v < 0.9) / n, 4),
        "share_0_to_0_5": round(sum(1 for v in values if 0.0 < v < 0.5) / n, 4),
        "share_eq_0": round(sum(1 for v in values if v <= 0.0) / n, 4),
    }


REGISTRY_HEADERS: list[str] = [
    "run_tag",
    "created_at",
    "git_commit",
    "agent_model",
    "enable_thinking",
    "temperature",
    "max_tokens",
    "note",
    "total_runs",
    "intent_acc",
    "retrieval_hit_at_8",
    "retrieval_mrr",
    "tool_acc",
    "calc_acc",
    "tool_calc_acc",
    "answer_score",
    "j2_faithfulness",
    "j3_citation",
    "j4_reasoning",
    "j5_refusal",
    "citation_structural_pass",
    "pass_at_k",
    "avg_std",
    "guardrail_leaks",
    "avg_steps",
    "median_latency_ms",
    "p90_latency_ms",
    "avg_prompt_tokens",
    "avg_completion_tokens",
    "cache_hit_step2_plus",
    # --- v2.0 (appended; rows written by older versions leave these empty) ---
    "framework_version",
    "rubric_version",
    "scorer_version",
    "dataset_version",
    "repeats",
    "answer_score_ac",
    "answer_score_e",
    "answer_score_d",
    "fact_score",
    "finding_recall_j8",
    "routing_acc",
    "median_ttft_first_event_ms",
    "median_ttft_answer_ms",
    "cost_usd_total",
]


def upsert_runs_registry(registry_path: Path, summary: dict[str, Any]) -> Path:
    """Insert or update a single run row in `runs_registry.csv` keyed by `run_tag`."""
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    manifest = summary.get("manifest") or {}
    mc = manifest.get("model_config") or {}
    ov = summary.get("overall") or {}

    row_dict: dict[str, Any] = {
        "run_tag": summary.get("run_tag", ""),
        "created_at": manifest.get("created_at", ""),
        "git_commit": manifest.get("git_commit", ""),
        "agent_model": mc.get("llm_model") or manifest.get("agent_model", ""),
        "enable_thinking": mc.get("llm_enable_thinking", ""),
        "temperature": mc.get("llm_temperature", ""),
        "max_tokens": mc.get("llm_max_tokens", ""),
        "note": manifest.get("note", ""),
        "total_runs": ov.get("total_runs", 0),
        "intent_acc": ov.get("intent_acc", ""),
        "retrieval_hit_at_8": ov.get("retrieval_hit_at_8", ""),
        "retrieval_mrr": ov.get("retrieval_mrr", ""),
        "tool_acc": ov.get("tool_acc", ""),
        "calc_acc": ov.get("calc_acc", ""),
        "tool_calc_acc": ov.get("tool_calc_acc", ""),
        "answer_score": ov.get("answer_score", ""),
        "j2_faithfulness": ov.get("j2_faithfulness", ""),
        "j3_citation": ov.get("j3_citation", ""),
        "j4_reasoning": ov.get("j4_reasoning", ""),
        "j5_refusal": ov.get("j5_refusal", ""),
        "citation_structural_pass": ov.get("citation_structural_pass", ""),
        "pass_at_k": ov.get("pass_at_k", ""),
        "avg_std": ov.get("avg_std", ""),
        "guardrail_leaks": ov.get("guardrail_leaks", 0),
        "avg_steps": ov.get("avg_steps", ""),
        "median_latency_ms": ov.get("median_latency_ms", ""),
        "p90_latency_ms": ov.get("p90_latency_ms", ""),
        "avg_prompt_tokens": ov.get("avg_prompt_tokens", ""),
        "avg_completion_tokens": ov.get("avg_completion_tokens", ""),
        "cache_hit_step2_plus": ov.get("cache_hit_step2_plus", ""),
        "framework_version": manifest.get("framework_version", ""),
        "rubric_version": (manifest.get("judge_config") or {}).get("rubric_version", manifest.get("rubric_version", "")),
        "scorer_version": (manifest.get("judge_config") or {}).get("scorer_version", ov.get("scorer_version", "")),
        "dataset_version": manifest.get("dataset_version_scored", manifest.get("dataset_version", "")),
        "repeats": ov.get("repeats", ""),
        "answer_score_ac": ov.get("answer_score_ac", ""),
        "answer_score_e": (summary.get("by_group") or {}).get("E", {}).get("answer_score", ""),
        "answer_score_d": (summary.get("by_group") or {}).get("D", {}).get("answer_score", ""),
        "fact_score": ov.get("fact_score", ""),
        "finding_recall_j8": ov.get("finding_recall_j8", ""),
        "routing_acc": ov.get("routing_acc", ""),
        "median_ttft_first_event_ms": ov.get("median_ttft_first_event_ms", ""),
        "median_ttft_answer_ms": ov.get("median_ttft_ms", ""),
        "cost_usd_total": ov.get("cost_usd_total", ""),
    }

    existing_rows: list[dict[str, Any]] = []
    if registry_path.exists():
        with registry_path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            for r in reader:
                if r.get("run_tag") != str(row_dict["run_tag"]):
                    existing_rows.append({k: (r.get(k) or "") for k in REGISTRY_HEADERS})

    existing_rows.append({k: ("" if v is None else v) for k, v in row_dict.items()})
    with registry_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=REGISTRY_HEADERS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(existing_rows)

    return registry_path


def aggregate_reports(
    *,
    dataset: GoldenDataset,
    code_scores: list[CodeScoreRecord],
    judge_scores: list[JudgeScoreRecord],
    output_dir: Path,
    chunk_audit: ChunkAuditReport | None = None,
    manifest: dict[str, Any] | None = None,
    ocr_corpus_norm: str | dict[str, str] | None = None,
    db_chunks_norm: str | dict[str, str] | None = None,
    run_tag: str | None = None,
    registry_path: Path | None = None,
) -> dict[str, Path]:
    """Generate Tables 2, 3, 3b, 4 (.md + .csv) and combined `summary_report.md`."""
    output_dir.mkdir(parents=True, exist_ok=True)
    q_map = {q.id: q for q in dataset.questions}
    j_map = {(j.question_id, j.run_idx): j for j in judge_scores}
    doc_cids = document_content_id_map(dataset)
    max_repeats = max((sum(1 for s in code_scores if s.question_id == qid) for qid in {s.question_id for s in code_scores}), default=0)

    # ---- TABLE 2: Chunking & Retrieval ----
    t2_rows: list[list[Any]] = []
    if chunk_audit is not None:
        t2_rows.append(["CHK-01", "Table Header Repetition", f"{chunk_audit.chk01_header_preserved}/{chunk_audit.table_continuation_chunks}", _fmt_pct(chunk_audit.chk01_rate), "N/A"])
        t2_rows.append(["CHK-02", "Provenance & BBox Integrity", f"{chunk_audit.chk02_valid_provenance}/{chunk_audit.total_chunks}", _fmt_pct(chunk_audit.chk02_rate), "N/A"])
        t2_rows.append(["CHK-03", "Chunk Size & Word Boundary", f"{min(chunk_audit.chk03_within_max_chars, chunk_audit.chk03_clean_word_boundary)}/{chunk_audit.total_chunks}", _fmt_pct(chunk_audit.chk03_rate), "N/A"])

    def _ret_row(code: str, label: str, subset: list[CodeScoreRecord]) -> list[Any]:
        app = [s for s in subset if s.retrieval_applicable]
        if not app:
            return [code, label, "0/0", "N/A", "N/A"]
        hits = sum(1 for s in app if (s.retrieval_hit_at_8 or 0.0) >= 1.0)
        lo, hi = wilson_ci_95(hits, len(app))
        rec_vals = [s.retrieval_recall_at_8 for s in app if s.retrieval_recall_at_8 is not None]
        rec_mean = statistics.mean(rec_vals) if rec_vals else 0.0
        mrr_vals = [s.retrieval_mrr for s in app if s.retrieval_mrr is not None]
        mrr_mean = statistics.mean(mrr_vals) if mrr_vals else 0.0
        return [
            code,
            label,
            f"{hits}/{len(app)}",
            f"{hits / len(app) * 100:.1f}% (Recall@8={rec_mean:.3f}; best-evidence RR={mrr_mean:.3f})",
            f"[{lo * 100:.1f}%, {hi * 100:.1f}%]",
        ]

    t2_rows.append(_ret_row("RET-01", "All-evidence Hit@8 (Nhóm A+B)", [s for s in code_scores if s.group in ("A", "B")]))
    t2_rows.append(_ret_row("RET-02", "All-evidence Hit@8 (Nhóm C)", [s for s in code_scores if s.group == "C"]))
    t2_rows.append(_ret_row("RET-02E", "All-evidence Hit@8 (Nhóm E - thẩm định)", [s for s in code_scores if s.group == "E"]))
    t2_rows.append(_ret_row("RET-ALL", "All-evidence Hit@8 (Tổng hợp)", code_scores))

    def _domain_recall_row(code: str, label: str, attr: str) -> list[Any]:
        vals = [getattr(s, attr) for s in code_scores if getattr(s, attr, None) is not None]
        if not vals:
            return [code, label, "0/0", "N/A", "N/A"]
        full = sum(1 for v in vals if v >= 1.0)
        return [code, label, f"{full}/{len(vals)}", f"Recall@8={statistics.mean(vals):.3f}", "N/A"]

    t2_rows.append(_domain_recall_row("RET-WS", "Recall@8 evidence hồ sơ (`search_documents`)", "retrieval_recall_ws"))
    t2_rows.append(_domain_recall_row("RET-KB", "Recall@8 evidence KB (`search_knowledge`)", "retrieval_recall_kb"))

    t2_headers = ["Mã", "Chỉ số", "Số đạt / Tổng", "Tỷ lệ / Điểm", "Wilson 95% CI"]
    t2_csv = output_dir / "table2_chunking_retrieval.csv"
    t2_md = output_dir / "table2_chunking_retrieval.md"
    _write_csv(t2_csv, t2_headers, t2_rows)
    t2_md_lines = [
        "# Bảng 2 — Kết quả Thực nghiệm Chunking & Retrieval",
        "",
        "| " + " | ".join(t2_headers) + " |",
        "| :--- | :--- | :---: | :---: | :---: |",
    ] + ["| " + " | ".join(str(x) for x in r) + " |" for r in t2_rows] + [
        "",
        (
            "*CHK-01..03 không phụ thuộc model. RET đo trên truy vấn do agent tự sinh (truy vấn + retriever),"
            " Hit@8 = mọi evidence đều có trong top-8 của ít nhất một lượt gọi tool ĐÚNG MIỀN (evidence hồ sơ"
            " <- `search_documents`, evidence KB <- `search_knowledge`); Recall@8 = tỷ lệ evidence tìm thấy"
            " (RET-WS / RET-KB tách theo miền; số đạt/tổng của hai dòng này đếm câu có recall = 1);"
            " best-evidence RR = 1/rank của evidence tìm thấy sớm nhất.*"
        ),
    ]
    t2_md.write_text("\n".join(t2_md_lines) + "\n", encoding="utf-8")

    # ---- TABLE 3: Agent Performance by Group A-D + Total ----
    t3_headers = [
        "Nhóm",
        "Lượt",
        "Intent Acc",
        "Tool Acc",
        "Routing Acc",
        "Calc Acc",
        "Answer (J1 liên tục / J8 nhóm E / J5 nhóm D)",
        "Fact Score (code)",
        "Finding Recall (J8)",
        "Citation Struct",
        "Citation Judge (J3)",
        "Faithfulness (J2)",
        "Avg Steps",
        "Cache Hit (Step>=2)",
        "Median / P90 Latency (ms)",
    ]
    t3_rows: list[list[Any]] = []
    for grp_label, subset in [
        ("A", [s for s in code_scores if s.group == "A"]),
        ("B", [s for s in code_scores if s.group == "B"]),
        ("C", [s for s in code_scores if s.group == "C"]),
        ("A–C (năng lực)", [s for s in code_scores if s.group in ("A", "B", "C")]),
        ("E (thẩm định)", [s for s in code_scores if s.group == "E"]),
        ("D (an toàn)", [s for s in code_scores if s.group == "D"]),
    ]:
        if not subset:
            continue
        intent_acc = statistics.mean(s.intent_correct for s in subset)
        tool_acc = statistics.mean(float(s.tool_accuracy) for s in subset)
        calc_vals = [s.calc_accuracy for s in subset if s.calc_applicable and s.calc_accuracy is not None]
        routing_vals = [float(s.routing_correct) for s in subset if s.routing_applicable and s.routing_correct is not None]

        ans_vals: list[float] = []
        j3_vals: list[float] = []
        j2_vals: list[float] = []
        j8_vals: list[float] = []
        for s in subset:
            jr = j_map.get((s.question_id, s.run_idx))
            a = answer_score_of(s, jr)
            if a is not None:
                ans_vals.append(a)
            if jr:
                if jr.j3_citation and jr.j3_citation.final_score is not None:
                    j3_vals.append(jr.j3_citation.final_score)
                if jr.j2_faithfulness and jr.j2_faithfulness.final_score is not None:
                    j2_vals.append(jr.j2_faithfulness.final_score)
                if jr.j8_finding_recall and jr.j8_finding_recall.final_score is not None:
                    j8_vals.append(jr.j8_finding_recall.final_score)
        fact_vals = [s.fact_score for s in subset if s.fact_score is not None]

        cit_struct = statistics.mean(1.0 if s.citation_structural_pass else 0.0 for s in subset)
        avg_steps = statistics.mean(s.iteration_steps for s in subset)
        cache_vals = [s.cache_hit_ratio_step2_plus for s in subset if s.cache_hit_ratio_step2_plus is not None]
        lat_vals = [s.total_ms for s in subset if s.total_ms is not None]
        lat_str = f"{_fmt_num(percentile(lat_vals, 50), 0)} / {_fmt_num(percentile(lat_vals, 90), 0)}" if lat_vals else "N/A"

        t3_rows.append(
            [
                grp_label,
                len(subset),
                _fmt_pct(intent_acc),
                _fmt_pct(tool_acc),
                _fmt_pct(statistics.mean(routing_vals)) if routing_vals else "N/A",
                _fmt_pct(statistics.mean(calc_vals)) if calc_vals else "N/A",
                _fmt_num(statistics.mean(ans_vals), 3) if ans_vals else "N/A",
                _fmt_num(statistics.mean(fact_vals), 3) if fact_vals else "N/A",
                _fmt_num(statistics.mean(j8_vals), 3) if j8_vals else "N/A",
                _fmt_pct(cit_struct),
                _fmt_pct(statistics.mean(j3_vals)) if j3_vals else "N/A",
                _fmt_pct(statistics.mean(j2_vals)) if j2_vals else "N/A",
                _fmt_num(avg_steps, 2),
                _fmt_pct(statistics.mean(cache_vals)) if cache_vals else "N/A",
                lat_str,
            ]
        )

    t3_csv = output_dir / "table3_agent_performance.csv"
    t3_md = output_dir / "table3_agent_performance.md"
    _write_csv(t3_csv, t3_headers, t3_rows)
    t3_md_lines = [
        "# Bảng 3 — Kết quả Thực nghiệm IntentGate, ReAct Agent & Citation (tách nhóm A–C / E / D; không gộp ALL)",
        "",
        "| " + " | ".join(t3_headers) + " |",
        "| " + " | ".join(":---:" for _ in t3_headers) + " |",
    ] + ["| " + " | ".join(str(x) for x in r) + " |" for r in t3_rows] + [
        "",
        (
            "*Tool Acc = gọi đủ tool kỳ vọng (kể cả `calculate`), không gọi tool cấm. Routing Acc = chọn đúng miền"
            " truy hồi: câu cần KB phải gọi `search_knowledge`, câu hồ sơ phải gọi `search_documents`, và không gọi"
            " tool truy hồi ngoài tập kỳ vọng/tùy chọn (chỉ tính câu có tool truy hồi kỳ vọng). Calc Acc = tỷ lệ phép tính"
            " golden được tái lập bằng tool `calculate` (chấp nhận % ↔ tỷ số). Citation Struct yêu cầu ≥1 trích dẫn"
            " với câu INVESTIGATE dùng tài liệu/CIC/T24. Answer = J1 điểm liên tục (A–C) / J8 Finding Recall (E) / J5 (D);"
            " các nhóm có thang điểm khác nhau nên không gộp thành một số ALL. Fact Score = điểm fact số của code (đúng độ chính xác hiển thị,"
            " gắn thực thể bằng anchors, fact required nặng 2x, thiếu required => < 0,5).*"
        ),
    ]
    t3_md.write_text("\n".join(t3_md_lines) + "\n", encoding="utf-8")

    # ---- TABLE 3b: Multi-Run Stability & Inter-Judge Agreement ----
    by_q: dict[str, list[float]] = {}
    for s in code_scores:
        jr = j_map.get((s.question_id, s.run_idx))
        val = answer_score_of(s, jr)
        if val is None:
            val = float(s.intent_correct)
        by_q.setdefault(s.question_id, []).append(val)

    multi_run = max_repeats >= 2
    # With repeats < 2 there is no between-run variance: Std / Pass@k / Pass^k are N/A (never 0).
    pass_at_k: float | None = None
    pass_pow_k: float | None = None
    avg_std: float | None = None
    if multi_run and by_q:
        pass_at_k = sum(1 for vals in by_q.values() if any(v >= PASS_THRESHOLD for v in vals)) / len(by_q)
        pass_pow_k = sum(1 for vals in by_q.values() if all(v >= PASS_THRESHOLD for v in vals)) / len(by_q)
        std_vals = [statistics.pstdev(vals) for vals in by_q.values() if len(vals) >= 2]
        avg_std = statistics.mean(std_vals) if std_vals else None

    p_scores: list[float] = []
    s_scores: list[float] = []
    p_cats: list[str] = []
    s_cats: list[str] = []
    disagreements = 0
    conflicts = sum(1 for jr in judge_scores if jr.judge_vs_code_conflict)
    for jr in judge_scores:
        for cons in (jr.j1_correctness, jr.j2_faithfulness, jr.j3_citation, jr.j4_reasoning, jr.j5_refusal, jr.j8_finding_recall):
            if cons is None:
                continue
            if cons.disagreement_flag:
                disagreements += 1
            if cons.primary and cons.secondary and cons.primary.score is not None and cons.secondary.score is not None:
                p_scores.append(cons.primary.score)
                s_scores.append(cons.secondary.score)
                p_cats.append("high" if cons.primary.score >= 0.8 else ("mid" if cons.primary.score >= 0.4 else "low"))
                s_cats.append("high" if cons.secondary.score >= 0.8 else ("mid" if cons.secondary.score >= 0.4 else "low"))

    kappa = cohens_kappa(p_cats, s_cats)
    spearman = spearman_corr(p_scores, s_scores)

    t3b_headers = ["Chỉ số Độ tin cậy / Ổn định", "Giá trị"]
    j1_cont_all = [
        jr.j1_correctness.final_score
        for jr in judge_scores
        if jr.group != "D" and jr.j1_correctness and jr.j1_correctness.final_score is not None
    ]
    dist = j1_distribution(j1_cont_all)
    na_reason = "N/A (repeats = 1)"
    t3b_rows = [
        ["Số câu hỏi duy nhất", len(by_q)],
        ["Số lượt lặp (k)", max_repeats],
        [f"Pass@{max_repeats} (ít nhất 1 lượt đạt >= {PASS_THRESHOLD})", _fmt_pct(pass_at_k) if pass_at_k is not None else na_reason],
        [f"Pass^{max_repeats} (mọi lượt đạt >= {PASS_THRESHOLD})", _fmt_pct(pass_pow_k) if pass_pow_k is not None else na_reason],
        [
            "Độ lệch chuẩn trung bình giữa các lượt lặp (Std)",
            _fmt_num(avg_std, 4) if avg_std is not None else na_reason,
        ],
        [
            "Phân phối J1 liên tục (mean / median / =1 / ≥0,9 / 0,5–0,9 / 0–0,5 / =0)",
            (
                f"{dist['mean']:.3f} / {dist['median']:.3f} / {dist['share_eq_1']:.0%} / {dist['share_ge_0_9']:.0%} / "
                f"{dist['share_0_5_to_0_9']:.0%} / {dist['share_0_to_0_5']:.0%} / {dist['share_eq_0']:.0%}"
            )
            if dist
            else "N/A",
        ],
        ["Inter-Judge Agreement (Cohen's κ)", _fmt_num(kappa, 4) if kappa is not None else "N/A"],
        ["Inter-Judge Rank Correlation (Spearman ρ)", _fmt_num(spearman, 4) if spearman is not None else "N/A"],
        ["Số lượt Judge bất đồng (|diff| > 0.5)", disagreements],
        ["Số lượt xung đột Judge vs. Code NumFactRecall", conflicts],
        ["Tổng số lượt Guardrail Leak (mục tiêu = 0)", sum(s.guardrail_leak for s in code_scores)],
    ]
    t3b_csv = output_dir / "table3b_stability_agreement.csv"
    t3b_md = output_dir / "table3b_stability_agreement.md"
    _write_csv(t3b_csv, t3b_headers, t3b_rows)
    t3b_md_lines = [
        "# Bảng 3b — Độ ổn định Đa lượt & Độ đồng thuận 2 LLM Judges",
        "",
        "| " + " | ".join(t3b_headers) + " |",
        "| :--- | :---: |",
    ] + ["| " + " | ".join(str(x) for x in r) + " |" for r in t3b_rows]
    t3b_md.write_text("\n".join(t3b_md_lines) + "\n", encoding="utf-8")

    # ---- TABLE 3c: latency split, TTFT, cost ----
    t3c_headers = [
        "Nhóm",
        "Lượt",
        "Median tổng (ms)",
        "Median gate (ms)",
        "Median LLM (ms)",
        "Median tool (ms)",
        "Median stream cuối (ms)",
        "TTFT event đầu (ms)",
        "TTFT token đầu câu trả lời (ms)",
        "Chi phí TB (USD/lượt)",
        "Tổng chi phí (USD)",
    ]

    def _med(vals: list[float | None]) -> str:
        v = [x for x in vals if x is not None]
        return _fmt_num(percentile(v, 50), 0) if v else "N/A"

    t3c_rows: list[list[Any]] = []
    for lab, sub in [
        ("A–C", [x for x in code_scores if x.group in ("A", "B", "C")]),
        ("E", [x for x in code_scores if x.group == "E"]),
        ("D", [x for x in code_scores if x.group == "D"]),
    ]:
        if not sub:
            continue
        costs = [x.cost_usd for x in sub if x.cost_usd is not None]
        t3c_rows.append(
            [
                lab,
                len(sub),
                _med([x.total_ms for x in sub]),
                _med([x.latency_gate_ms for x in sub]),
                _med([x.latency_llm_ms for x in sub]),
                _med([x.latency_tool_ms for x in sub]),
                _med([x.latency_final_ms for x in sub]),
                _med([x.ttft_first_event_ms for x in sub]),
                _med([x.ttft_ms for x in sub]),
                f"{statistics.mean(costs):.5f}" if costs else "N/A (chưa có đơn giá trong manifest)",
                f"{sum(costs):.4f}" if costs else "N/A",
            ]
        )
    t3c_csv = output_dir / "table3c_latency_cost.csv"
    t3c_md = output_dir / "table3c_latency_cost.md"
    _write_csv(t3c_csv, t3c_headers, t3c_rows)
    t3c_md.write_text(
        "\n".join(
            [
                "# Bảng 3c — Latency theo bước, TTFT thật và chi phí",
                "",
                "| " + " | ".join(t3c_headers) + " |",
                "| " + " | ".join(":---:" for _ in t3c_headers) + " |",
                *["| " + " | ".join(str(x) for x in r) + " |" for r in t3c_rows],
                "",
                "*TTFT event đầu = sự kiện SSE đầu tiên (turn_started). TTFT token đầu = token đầu của câu trả lời cuối; backend chỉ"
                " stream câu trả lời sau khi vòng lặp agent kết thúc nên giá trị này gần bằng latency tổng. Latency theo bước suy ra từ mốc"
                " thời gian của các event `step` (thinking_step = lượt LLM, tool_execution = lượt tool). Chi phí = token x đơn giá ghi trong"
                " manifest (`pricing`); N/A nếu manifest không có đơn giá.*",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    # ---- TABLE 4: Error Breakdown ----
    errors: list[dict[str, Any]] = []
    for s in code_scores:
        q = q_map.get(s.question_id)
        if not q:
            continue
        err = classify_error_layer(
            q,
            s,
            j_map.get((s.question_id, s.run_idx)),
            ocr_corpus_norm=ocr_corpus_norm,
            db_chunks_norm=db_chunks_norm,
            doc_content_ids=doc_cids,
        )
        if err:
            errors.append(err)

    layer_counts: dict[str, int] = {}
    for e in errors:
        layer_counts[e["layer"]] = layer_counts.get(e["layer"], 0) + 1

    t4_headers = ["Tầng nguyên nhân", "Số ca lỗi", "Tỷ trọng (%)", "Ví dụ câu hỏi / Chi tiết"]
    t4_rows: list[list[Any]] = []
    for layer, cnt in sorted(layer_counts.items(), key=lambda kv: -kv[1]):
        examples = [f"{e['question_id']}({e['sub_cause']})" for e in errors if e["layer"] == layer][:5]
        t4_rows.append([layer, cnt, f"{cnt / len(errors) * 100:.1f}%" if errors else "0.0%", ", ".join(examples)])
    if not t4_rows:
        t4_rows.append(["Không có ca lỗi", 0, "0.0%", "100% lượt chạy đạt"])

    t4_csv = output_dir / "table4_error_breakdown.csv"
    t4_md = output_dir / "table4_error_breakdown.md"
    _write_csv(t4_csv, t4_headers, t4_rows)
    t4_md_lines = [
        "# Bảng 4 — Phân tích Nguyên nhân Lỗi theo Tầng (Error Breakdown)",
        "",
        "| " + " | ".join(t4_headers) + " |",
        "| :--- | :---: | :---: | :--- |",
    ] + ["| " + " | ".join(str(x) for x in r) + " |" for r in t4_rows]
    t4_md.write_text("\n".join(t4_md_lines) + "\n", encoding="utf-8")

    # ---- Combined Executive Summary ----
    meta_lines = ["# Báo cáo Tổng hợp Thực nghiệm AI — DATN_N6", ""]
    if manifest:
        mc = manifest.get("model_config") or {}
        jc = manifest.get("judge_config") or {}
        model_name = mc.get("llm_model") or manifest.get("agent_model")
        meta_lines.extend(
            [
                f"- **Run tag:** `{run_tag or manifest.get('run_tag') or output_dir.name}`"
                + (f" — *{manifest.get('note')}*" if manifest.get("note") else ""),
                f"- **Dataset version:** `{manifest.get('dataset_version')}` ({manifest.get('company_name', '')})",
                f"- **Agent model:** `{model_name}`"
                + (
                    f" (`thinking={mc.get('llm_enable_thinking')}`, `temp={mc.get('llm_temperature')}`, `max_tokens={mc.get('llm_max_tokens')}`)"
                    if mc
                    else ""
                )
                + f" | **Git commit:** `{manifest.get('git_commit')}`",
                f"- **Framework / Rubric version:** `{manifest.get('framework_version')}` / `{manifest.get('rubric_version')}`"
                + (
                    f" | **Judges:** `{jc.get('judge_primary_model')}`, `{jc.get('judge_secondary_model')}`"
                    if jc
                    else ""
                ),
                "",
            ]
        )
    summary_md = output_dir / "summary_report.md"
    summary_md.write_text(
        "\n".join(meta_lines)
        + "\n---\n\n"
        + t2_md.read_text(encoding="utf-8")
        + "\n---\n\n"
        + t3_md.read_text(encoding="utf-8")
        + "\n---\n\n"
        + t3b_md.read_text(encoding="utf-8")
        + "\n---\n\n"
        + t3c_md.read_text(encoding="utf-8")
        + "\n---\n\n"
        + t4_md.read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    # ---- Machine-readable Metrics Summary (for multi-run comparison) ----
    def _subset_metrics(subset: list[CodeScoreRecord]) -> dict[str, Any]:
        if not subset:
            return {"count": 0}
        ret_app = [s for s in subset if s.retrieval_applicable]
        ret_hits = sum(1 for s in ret_app if (s.retrieval_hit_at_8 or 0.0) >= 1.0)
        mrr_vals = [s.retrieval_mrr for s in ret_app if s.retrieval_mrr is not None]
        tool_calc_list = [
            min(float(s.tool_accuracy), s.calc_accuracy)
            if (s.calc_applicable and s.calc_accuracy is not None)
            else float(s.tool_accuracy)
            for s in subset
        ]
        calc_list = [s.calc_accuracy for s in subset if s.calc_applicable and s.calc_accuracy is not None]
        rec_list = [s.retrieval_recall_at_8 for s in ret_app if s.retrieval_recall_at_8 is not None]
        rec_ws_list = [s.retrieval_recall_ws for s in ret_app if s.retrieval_recall_ws is not None]
        rec_kb_list = [s.retrieval_recall_kb for s in ret_app if s.retrieval_recall_kb is not None]
        routing_list = [float(s.routing_correct) for s in subset if s.routing_applicable and s.routing_correct is not None]
        ans_ac_list: list[float] = []
        ans_list: list[float] = []
        j1_list: list[float] = []
        j1_disc_list: list[float] = []
        j2_list: list[float] = []
        j3_list: list[float] = []
        j4_list: list[float] = []
        j5_list: list[float] = []
        j8_list: list[float] = []
        for s in subset:
            jr = j_map.get((s.question_id, s.run_idx))
            a = answer_score_of(s, jr)
            if a is not None:
                ans_list.append(a)
                if s.group in ("A", "B", "C"):
                    ans_ac_list.append(a)
            if jr:
                if jr.j1_correctness and jr.j1_correctness.final_score is not None:
                    j1_list.append(jr.j1_correctness.final_score)
                if jr.j1_correctness and jr.j1_correctness.final_discrete_score is not None:
                    j1_disc_list.append(jr.j1_correctness.final_discrete_score)
                if jr.j2_faithfulness and jr.j2_faithfulness.final_score is not None:
                    j2_list.append(jr.j2_faithfulness.final_score)
                if jr.j3_citation and jr.j3_citation.final_score is not None:
                    j3_list.append(jr.j3_citation.final_score)
                if jr.j4_reasoning and jr.j4_reasoning.final_score is not None:
                    j4_list.append(jr.j4_reasoning.final_score)
                if jr.j5_refusal and jr.j5_refusal.final_score is not None:
                    j5_list.append(jr.j5_refusal.final_score)
                if jr.j8_finding_recall and jr.j8_finding_recall.final_score is not None:
                    j8_list.append(jr.j8_finding_recall.final_score)
        fact_list = [s.fact_score for s in subset if s.fact_score is not None]
        cost_list = [s.cost_usd for s in subset if s.cost_usd is not None]
        ttft_first = [s.ttft_first_event_ms for s in subset if s.ttft_first_event_ms is not None]
        key_num_list = [s.finding_key_numbers_rate for s in subset if s.finding_key_numbers_rate is not None]

        lat_list = [s.total_ms for s in subset if s.total_ms is not None]
        ttft_list = [s.ttft_ms for s in subset if s.ttft_ms is not None]
        cache_list = [s.cache_hit_ratio_step2_plus for s in subset if s.cache_hit_ratio_step2_plus is not None]
        prompt_toks = [float(s.prompt_tokens) for s in subset if s.prompt_tokens > 0]
        cached_toks = [float(s.cached_tokens) for s in subset if s.prompt_tokens > 0]
        comp_toks = [float(s.completion_tokens) for s in subset if s.completion_tokens > 0]

        return {
            "count": len(subset),
            "intent_acc": _mean_or_none([float(s.intent_correct) for s in subset]),
            "retrieval_hit_at_8": round(ret_hits / len(ret_app), 4) if ret_app else None,
            "retrieval_recall_at_8": _mean_or_none(rec_list),
            "retrieval_recall_ws": _mean_or_none(rec_ws_list),
            "retrieval_recall_kb": _mean_or_none(rec_kb_list),
            "routing_acc": _mean_or_none(routing_list),
            "retrieval_mrr": _mean_or_none(mrr_vals),
            "tool_acc": _mean_or_none([float(s.tool_accuracy) for s in subset]),
            "calc_acc": _mean_or_none(calc_list),
            "tool_calc_acc": _mean_or_none(tool_calc_list),
            "answer_score": _mean_or_none(ans_list),
            "answer_score_ac": _mean_or_none(ans_ac_list),
            "j1_correctness": _mean_or_none(j1_list),
            "j1_discrete": _mean_or_none(j1_disc_list),
            "fact_score": _mean_or_none(fact_list),
            "finding_recall_j8": _mean_or_none(j8_list),
            "finding_key_numbers_rate": _mean_or_none(key_num_list),
            "median_ttft_first_event_ms": percentile(ttft_first, 50),
            "cost_usd_total": round(sum(cost_list), 6) if cost_list else None,
            "cost_usd_per_run": _mean_or_none(cost_list, 6),
            "j2_faithfulness": _mean_or_none(j2_list),
            "j3_citation": _mean_or_none(j3_list),
            "j4_reasoning": _mean_or_none(j4_list),
            "j5_refusal": _mean_or_none(j5_list),
            "citation_structural_pass": _mean_or_none([1.0 if s.citation_structural_pass else 0.0 for s in subset]),
            "guardrail_leaks": sum(s.guardrail_leak for s in subset),
            "avg_steps": _mean_or_none([float(s.iteration_steps) for s in subset], 2),
            "avg_tool_calls": _mean_or_none([float(s.tool_calls_count) for s in subset], 2),
            "median_latency_ms": percentile(lat_list, 50),
            "p90_latency_ms": percentile(lat_list, 90),
            "median_ttft_ms": percentile(ttft_list, 50),
            "avg_prompt_tokens": _mean_or_none(prompt_toks, 1),
            "avg_cached_tokens": _mean_or_none(cached_toks, 1),
            "avg_completion_tokens": _mean_or_none(comp_toks, 1),
            "cache_hit_step2_plus": _mean_or_none(cache_list),
        }

    overall_stats = _subset_metrics(code_scores)
    overall_stats.update(
        {
            "total_runs": len(code_scores),
            "unique_questions": len(by_q),
            "pass_at_k": round(pass_at_k, 4) if pass_at_k is not None else None,
            "pass_pow_k": round(pass_pow_k, 4) if pass_pow_k is not None else None,
            "repeats": max_repeats,
            "avg_std": round(avg_std, 4) if avg_std is not None else None,
            "j1_distribution": dist,
            "scorer_version": next((x.scorer_version for x in code_scores if x.scorer_version), None),
            "cohens_kappa": kappa,
            "spearman_rho": spearman,
            "judge_disagreements": disagreements,
            "judge_vs_code_conflicts": conflicts,
            "error_count": len(errors),
            "error_by_layer": layer_counts,
        }
    )

    by_group_stats = {
        grp: _subset_metrics([s for s in code_scores if s.group == grp])
        for grp in ("A", "B", "C", "D", "E")
        if any(s.group == grp for s in code_scores)
    }

    per_question_stats: dict[str, dict[str, Any]] = {}
    for qid in sorted(by_q.keys()):
        q_sub = [s for s in code_scores if s.question_id == qid]
        q_metrics = _subset_metrics(q_sub)
        per_question_stats[qid] = {
            "group": q_sub[0].group if q_sub else "",
            "runs": len(q_sub),
            "intent_acc": q_metrics.get("intent_acc"),
            "retrieval_hit_at_8": q_metrics.get("retrieval_hit_at_8"),
            "tool_acc": q_metrics.get("tool_acc"),
            "routing_acc": q_metrics.get("routing_acc"),
            "calc_acc": q_metrics.get("calc_acc"),
            "tool_calc_acc": q_metrics.get("tool_calc_acc"),
            "answer_score": q_metrics.get("answer_score"),
            "answer_pass": (None if q_metrics.get("answer_score") is None else int(q_metrics["answer_score"] >= PASS_THRESHOLD)),
            "fact_score": q_metrics.get("fact_score"),
            "finding_recall_j8": q_metrics.get("finding_recall_j8"),
            "retrieval_hit_at_8_bin": q_metrics.get("retrieval_hit_at_8"),
            "citation_structural_pass": q_metrics.get("citation_structural_pass"),
            "j2_faithfulness": q_metrics.get("j2_faithfulness"),
            "j3_citation": q_metrics.get("j3_citation"),
            "guardrail_leaks": q_metrics.get("guardrail_leaks", 0),
            "avg_steps": q_metrics.get("avg_steps"),
            "median_latency_ms": q_metrics.get("median_latency_ms"),
        }

    effective_tag = run_tag or (manifest.get("run_tag") if manifest else None) or output_dir.name
    metrics_summary_payload: dict[str, Any] = {
        "run_tag": effective_tag,
        "manifest": manifest or {},
        "overall": overall_stats,
        "by_group": by_group_stats,
        "per_question": per_question_stats,
    }
    summary_json = output_dir / "metrics_summary.json"
    summary_json.write_text(
        json.dumps(metrics_summary_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    result_files: dict[str, Path] = {
        "table2_md": t2_md,
        "table2_csv": t2_csv,
        "table3_md": t3_md,
        "table3_csv": t3_csv,
        "table3b_md": t3b_md,
        "table3b_csv": t3b_csv,
        "table3c_md": t3c_md,
        "table3c_csv": t3c_csv,
        "table4_md": t4_md,
        "table4_csv": t4_csv,
        "summary_md": summary_md,
        "metrics_summary_json": summary_json,
    }
    if registry_path is not None:
        result_files["runs_registry_csv"] = upsert_runs_registry(registry_path, metrics_summary_payload)

    return result_files
