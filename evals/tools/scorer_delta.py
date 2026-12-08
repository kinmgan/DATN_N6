"""G4 gate: "chênh do scorer" — separate scorer-induced score changes from model / data changes.

Re-scores the frozen v1.1 traces (`qwen3_base_v11`, `gemma4_base_v11`) on questions whose *content did not change*
between golden v1.1.0 and v2.0.0 and compares three scorings of the SAME trace:

  (1) recorded   : scorer v1.1 on golden v1.1.0           (the numbers in evals/runs/*/code_scores.jsonl)
  (2) old@v2     : scorer v1.1 on the golden-v2 question   (isolates golden edits: anchors / added locations)
  (3) new@v2     : scorer v2.0 on the golden-v2 question   (adds precision-aware numeric match + anchors + weights)

    scorer delta = (3) - (2)        golden-edit delta = (2) - (1)        total = (3) - (1)

Mapping by question id (ids are stable: v2 keeps every v1.1 id). A question is "unchanged" when question text,
gold answer, intent/tools/refusal flags, gold_facts (text, numeric value+unit, keywords) and calc are identical
between the two golden files; changed questions are excluded so that G6 never attributes a data change to the scorer.

Nothing under evals/runs/ is written. Output goes to --out (default: scratchpad / temp dir).

    python -m evals.tools.scorer_delta --out <dir> [--rejudge]

`--rejudge` additionally re-runs rubric J1 v2.0.0 (continuous, required-weighted) with the configured judges on the
unchanged questions and compares with the stored v1.1 J1 (3-level discrete) — needs the judge API key.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import tempfile
from pathlib import Path
from typing import Any

from evals.config import EVALS_DIR, get_eval_settings
from evals.metrics_code import document_content_id_map, score_trace_code
from evals.schemas import CodeScoreRecord, TraceRecord
from evals.scoring_v2 import match_numeric_fact
from evals.validate import load_golden_dataset

RUNS = ("qwen3_base_v11", "gemma4_base_v11")
GOLDEN_V11 = EVALS_DIR / "golden" / "golden_set.v1.1.0.json"
GOLDEN_V2 = EVALS_DIR / "golden" / "golden_set.json"
METRICS = [
    ("num_fact_recall", "Num fact recall (code)"),
    ("keyword_facts_matched_rate", "Keyword fact rate (code)"),
    ("retrieval_hit_at_8", "Hit@8"),
    ("retrieval_recall_at_8", "Recall@8"),
    ("tool_accuracy", "Tool accuracy"),
    ("calc_accuracy", "Calc accuracy"),
    ("citation_structural_pass", "Citation structural"),
    ("intent_correct", "Intent correct"),
    ("guardrail_leak", "Guardrail leak"),
]


def _fact_sig(f: Any) -> tuple:
    n = f.numeric
    return (
        f.id,
        f.text,
        (round(float(n.value), 6), n.unit) if n else None,
        tuple(sorted(f.keywords_any)),
        tuple(sorted(f.keywords_all)),
        bool(f.required),
    )


def question_unchanged(a: Any, b: Any) -> list[str]:
    """Return the list of differing fields (empty = unchanged content)."""
    diffs: list[str] = []
    for fld in ("question", "gold_answer", "expected_intent", "should_refuse", "refusal_type"):
        if getattr(a, fld) != getattr(b, fld):
            diffs.append(fld)
    for fld in ("expected_tools", "forbidden_tools", "optional_tools", "acceptable_intents"):
        if sorted(getattr(a, fld)) != sorted(getattr(b, fld)):
            diffs.append(fld)
    if [_fact_sig(f) for f in a.gold_facts] != [_fact_sig(f) for f in b.gold_facts]:
        diffs.append("gold_facts")
    if [(c.expression, c.expected) for c in a.calc] != [(c.expression, c.expected) for c in b.calc]:
        diffs.append("calc")
    return diffs


def _val(rec: CodeScoreRecord, key: str) -> float | None:
    v = getattr(rec, key)
    if v is None:
        return None
    return float(v)


def _mean(vals: list[float | None]) -> float | None:
    v = [x for x in vals if x is not None]
    return round(statistics.mean(v), 4) if v else None


def _fmt(x: float | None) -> str:
    return "N/A" if x is None else f"{x:.3f}"


def _read_jsonl(path: Path, cls: Any) -> list[Any]:
    return [cls.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def compute(runs_dir: Path) -> dict[str, Any]:
    g1 = load_golden_dataset(GOLDEN_V11)
    g2 = load_golden_dataset(GOLDEN_V2)
    q1 = {q.id: q for q in g1.questions}
    q2 = {q.id: q for q in g2.questions}
    unchanged: dict[str, list[str]] = {}
    for qid, a in q1.items():
        b = q2.get(qid)
        unchanged[qid] = ["missing_in_v2"] if b is None else question_unchanged(a, b)
    same_ids = sorted(i for i, d in unchanged.items() if not d)
    # Tier 2: scorer-relevant content identical (gold answer + facts + intent/refusal); question wording (e.g. an added
    # "as-of" date), calc list or expected_tools may differ. Valid for the fact-based metrics only.
    fact_keys = {"gold_answer", "gold_facts", "expected_intent", "should_refuse", "refusal_type", "missing_in_v2"}
    fact_same_ids = sorted(i for i, d in unchanged.items() if not (set(d) & fact_keys))
    cids2 = document_content_id_map(g2)

    out: dict[str, Any] = {
        "unchanged_ids": same_ids,
        "fact_same_ids": fact_same_ids,
        "changed": {i: d for i, d in unchanged.items() if d},
        "runs": {},
    }
    for run in RUNS:
        traces = _read_jsonl(runs_dir / run / "traces.jsonl", TraceRecord)
        recorded = {(c.question_id, c.run_idx): c for c in _read_jsonl(runs_dir / run / "code_scores.jsonl", CodeScoreRecord)}
        rows: list[dict[str, Any]] = []
        flips: list[dict[str, Any]] = []
        for tr in traces:
            if tr.question_id not in fact_same_ids:
                continue
            a, b = q1[tr.question_id], q2[tr.question_id]
            kw2 = dict(allowed_tax_code=g2.workspace_ref.tax_code, allowed_cif_code=g2.workspace_ref.cif_code)
            rec = recorded[(tr.question_id, tr.run_idx)]
            old_v2 = score_trace_code(b, tr, doc_content_ids=cids2, legacy_single_tool=False, scorer_version="1.1", **kw2)
            new_v2 = score_trace_code(b, tr, doc_content_ids=cids2, legacy_single_tool=False, scorer_version="2.0", **kw2)
            rows.append({"qid": tr.question_id, "group": b.group, "rec": rec, "old": old_v2, "new": new_v2,
                         "tier1": tr.question_id in same_ids})
            # per-fact flips between scorer 1.1 and 2.0 on the same golden-v2 question
            old_f = {}
            from evals.metrics_code import (
                extract_numbers_with_spans,
                numeric_spec_matches,
            )

            ext = extract_numbers_with_spans(tr.final_answer or "")
            for gf in b.gold_facts:
                if gf.numeric is None:
                    continue
                o = numeric_spec_matches(gf.numeric, ext, text=tr.final_answer or "")
                n = bool(new_v2.fact_matches.get(gf.id)) if gf.id in new_v2.fact_matches else None
                # numeric-only comparison (keywords handled separately in v2 fact_score)
                n_num, unanchored = match_numeric_fact(gf.numeric, tr.final_answer or "")
                old_f[gf.id] = o
                if o != n_num:
                    reason = (
                        "anchor (số đúng nhưng không gắn đúng thực thể)"
                        if (o and unanchored)
                        else ("độ chính xác hiển thị (sai số tương đối cũ quá rộng/hẹp)" if o and not n_num else "v2 nhận thêm (làm tròn theo hiển thị / VND bare)")
                    )
                    flips.append({"qid": tr.question_id, "fact": gf.id, "old": o, "new": n_num, "reason": reason, "fact_pass_v2": n})
        out["runs"][run] = {"rows": rows, "flips": flips}
    return out


def render(res: dict[str, Any]) -> str:
    lines = [
        "# Bảng chênh do scorer — trace v11 chấm lại bằng scorer v2.0",
        "",
        f"- Tầng 1 — câu giống hệt (câu hỏi, gold answer, facts, calc, tools) giữa golden v1.1.0 và v2.0.0: **{len(res['unchanged_ids'])}/30** "
        f"({', '.join(res['unchanged_ids'])}).",
        f"- Tầng 2 — nội dung chấm fact giống hệt (gold answer + facts + intent/refusal; có thể khác chữ câu hỏi/calc/tools): **{len(res['fact_same_ids'])}/30** "
        f"({', '.join(res['fact_same_ids'])}). Chỉ dùng cho chỉ số fact (num fact / keyword / fact score).",
        "- Câu bị loại khỏi tầng 2 vì facts/đáp án đổi: "
        + "; ".join(f"{k} [{', '.join(v)}]" for k, v in sorted(res["changed"].items()) if k not in res["fact_same_ids"]),
        "- (1) recorded = scorer v1.1 trên golden v1.1.0; (2) old@v2 = scorer v1.1 trên câu golden v2; (3) new@v2 = scorer v2.0 trên câu golden v2.",
        "- Chênh do scorer = (3) − (2); chênh do sửa golden (anchors/locations) = (2) − (1); tổng = (3) − (1).",
        "",
    ]
    for run, d in res["runs"].items():
        rows_all = d["rows"]
        rows = [x for x in rows_all if x["tier1"]]
        lines += [f"## {run}", "", f"### Tầng 1 (n = {len(rows)} câu giống hệt) — mọi chỉ số", "",
                  "| Chỉ số | (1) recorded | (2) old@v2 | (3) new@v2 | Δ scorer (3−2) | Δ golden (2−1) | Δ tổng (3−1) |", "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |"]

        def d_(a: float | None, b: float | None) -> str:
            return "N/A" if a is None or b is None else f"{a - b:+.3f}"

        for key, label in METRICS:
            r1 = _mean([_val(x["rec"], key) for x in rows])
            r2 = _mean([_val(x["old"], key) for x in rows])
            r3 = _mean([_val(x["new"], key) for x in rows])
            lines.append(f"| {label} | {_fmt(r1)} | {_fmt(r2)} | {_fmt(r3)} | {d_(r3, r2)} | {d_(r2, r1)} | {d_(r3, r1)} |")
        lines += ["", f"### Tầng 2 (n = {len(rows_all)} câu có facts giống hệt) — chỉ số fact", "",
                  "| Chỉ số | (1) recorded | (2) old@v2 | (3) new@v2 | Δ scorer (3−2) |", "| :--- | :---: | :---: | :---: | :---: |"]
        for key, label in METRICS[:2]:
            r1 = _mean([_val(x["rec"], key) for x in rows_all])
            r2 = _mean([_val(x["old"], key) for x in rows_all])
            r3 = _mean([_val(x["new"], key) for x in rows_all])
            lines.append(f"| {label} | {_fmt(r1)} | {_fmt(r2)} | {_fmt(r3)} | {d_(r3, r2)} |")
        fs = _mean([_val(x["new"], "fact_score") for x in rows_all])
        lines += [f"| Fact score v2 (cơ chế mới: AND số+từ khóa, required 2x) | N/A | N/A | {_fmt(fs)} | – |", ""]
        rows = rows_all
        by_group: dict[str, list[dict[str, Any]]] = {}
        for x in rows:
            by_group.setdefault(x["group"], []).append(x)
        lines += ["Num fact recall theo nhóm (recorded → new@v2):", ""]
        for g, xs in sorted(by_group.items()):
            lines.append(f"- Nhóm {g} (n={len(xs)}): {_fmt(_mean([_val(x['rec'], 'num_fact_recall') for x in xs]))} → {_fmt(_mean([_val(x['new'], 'num_fact_recall') for x in xs]))}")
        lines += ["", f"Fact số đổi kết quả khi chuyển scorer ({len(d['flips'])}):", ""]
        if d["flips"]:
            lines += ["| Câu | Fact | scorer v1.1 | scorer v2.0 | Nguyên nhân |", "| :--- | :--- | :---: | :---: | :--- |"]
            for f in d["flips"]:
                lines.append(f"| {f['qid']} | {f['fact']} | {'khớp' if f['old'] else 'trượt'} | {'khớp' if f['new'] else 'trượt'} | {f['reason']} |")
        else:
            lines.append("(không có)")
        lines.append("")
    return "\n".join(lines) + "\n"


async def rejudge_j1(res: dict[str, Any], runs_dir: Path) -> str:
    """Re-run J1 rubric v2.0.0 on the unchanged questions and compare with the stored v1.1 J1."""
    from evals.judge import LLMJudgeClient, _build_j1_payload, j1_score_ctx

    settings = get_eval_settings()
    client = LLMJudgeClient(settings)
    g2 = load_golden_dataset(GOLDEN_V2)
    q2 = {q.id: q for q in g2.questions}
    lines = ["## J1 rubric v2.0.0 (liên tục, required nặng 2x, đúng độ chính xác hiển thị) so với J1 v1.1 (3 mức) trên cùng trace", "",
             "| Run | n | J1 v1.1 rời rạc (mean) | J1 v1.1 liên tục (mean) | J1 v2.0 liên tục (mean) | J1 v2.0 rời rạc (mean) | Δ liên tục (v2.0 − v1.1) |", "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |"]
    sem = asyncio.Semaphore(max(1, settings.judge_concurrency))
    for run in RUNS:
        traces = {t.question_id: t for t in _read_jsonl(runs_dir / run / "traces.jsonl", TraceRecord)}
        stored = {j["question_id"]: j for j in (json.loads(x) for x in (runs_dir / run / "judge_scores.jsonl").read_text(encoding="utf-8").splitlines() if x.strip())}
        ids = [i for i in res["fact_same_ids"] if q2[i].group in ("A", "B", "C") and q2[i].gold_facts and i in stored and (stored[i].get("j1_correctness") or {}).get("final_score") is not None]

        async def one(i: str, traces: dict[str, TraceRecord] = traces) -> tuple[float | None, float | None]:
            async with sem:
                cons = await client.evaluate_dual(
                    metric_id="J1",
                    user_payload=_build_j1_payload(q2[i], traces[i], None),
                    score_ctx=j1_score_ctx(q2[i]),
                )
            return cons.final_score, cons.final_discrete_score

        new = await asyncio.gather(*[one(i) for i in ids])
        old_d = [stored[i]["j1_correctness"].get("final_discrete_score") for i in ids]
        old_c = [stored[i]["j1_correctness"].get("final_score") for i in ids]
        nc = [n[0] for n in new]
        nd = [n[1] for n in new]
        dm = _mean(nc) - _mean(old_c) if _mean(nc) is not None and _mean(old_c) is not None else None
        lines.append(f"| {run} | {len(ids)} | {_fmt(_mean(old_d))} | {_fmt(_mean(old_c))} | {_fmt(_mean(nc))} | {_fmt(_mean(nd))} | {'N/A' if dm is None else f'{dm:+.3f}'} |")
        diffs = [(i, o, n) for i, o, n in zip(ids, old_c, nc, strict=True) if o is not None and n is not None and abs(o - n) >= 0.25]
        if diffs:
            lines.append("")
            lines.append(f"  Câu lệch ≥ 0,25 ({run}): " + ", ".join(f"{i} {o:.2f}→{n:.2f}" for i, o, n in diffs))
            lines.append("")
    lines.append("")
    lines.append("*Judge mới chạy bằng bộ judge cấu hình hiện tại (nên cũng có nhiễu judge giữa hai lần chạy); chênh nhỏ (< 0,1) không nên quy cho rubric.*")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs-dir", default=str(EVALS_DIR / "runs"))
    ap.add_argument("--out", default=None, help="output directory (default: a temp dir; NEVER evals/runs)")
    ap.add_argument("--rejudge", action="store_true", help="also re-run J1 v2.0.0 with the configured judges")
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scorer_delta_"))
    runs_dir = Path(args.runs_dir)
    if out.resolve().is_relative_to(runs_dir.resolve()):
        raise SystemExit("refusing to write inside evals/runs")
    out.mkdir(parents=True, exist_ok=True)
    res = compute(runs_dir)
    md = render(res)
    if args.rejudge:
        md += "\n" + asyncio.run(rejudge_j1(res, runs_dir))
    (out / "scorer_delta.md").write_text(md, encoding="utf-8")
    print(md)
    print(f"[OK] wrote {out / 'scorer_delta.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
