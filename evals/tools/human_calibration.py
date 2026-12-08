"""G4.5 — judge <-> human calibration kit (J1 / J2 / J8).

The user grades by hand; this tool never grades anything itself.

    # 1) export a stratified, blinded sample of 30 answers (15 per run) + a grading form
    python -m evals.tools.human_calibration export --runs qwen3_v2 gemma4_v2 --out evals/reports/calibration

    # 2) fill the *_human columns of  <out>/calibration_form.csv  (instructions inside <out>/README_calibration.md)

    # 3) agreement judge <-> human (Cohen's kappa unweighted + quadratic-weighted, raw agreement, Spearman)
    python -m evals.tools.human_calibration kappa --out evals/reports/calibration

The form hides the model name and every judge score (blinding); `calibration_key.json` keeps the mapping and the judge
verdicts and is read only by the `kappa` command. Sampling is stratified by group (A, B, C, E; D is excluded because J5
is not calibrated here) with a fixed seed, so the same runs always give the same sample.

Scales (judge continuous score is binned the same way so both sides are comparable):
  J1 human in {0, 0.5, 1}  : 1 = every required fact correct; 0.5 = partly correct / numbers right but key fact missing;
                             0 = wrong or no answer.           judge bins: >= 0.9 -> 1, >= 0.4 -> 0.5, else 0.
  J2 human in {0, 0.5, 1}  : 1 = every claim traceable to the evidence digest/tool outputs; 0.5 = some claims unsupported;
                             0 = mostly unsupported / invented.   judge bins: >= 0.8 -> 1, >= 0.4 -> 0.5, else 0.
  J8 human per finding     : found | partial | missed (columns F1..F8; leave blank where the question has no such finding).
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path
from typing import Any

from evals.aggregate import cohens_kappa, spearman_corr
from evals.config import EVALS_DIR
from evals.schemas import GoldenDataset, JudgeScoreRecord, TraceRecord
from evals.validate import load_golden_dataset

# Per-run quotas (15 per run -> 30 total). E has exactly 5 questions, J8 needs all of them.
QUOTA: dict[str, int] = {"A": 3, "B": 3, "C": 4, "E": 5}
FINDING_COLS = [f"F{i}" for i in range(1, 9)]
LEVELS_3 = ("0", "0.5", "1")


def _read_jsonl(path: Path, cls: Any) -> list[Any]:
    return [cls.model_validate_json(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def stratified_sample(
    candidates: dict[str, list[str]], quota: dict[str, int], rng: random.Random
) -> list[str]:
    """Pick `quota[g]` ids from each group (fewer if the group is small); leftover quota is filled from other groups."""
    chosen: list[str] = []
    for g, q in quota.items():
        pool = sorted(candidates.get(g, []))
        rng.shuffle(pool)
        chosen += pool[:q]
    short = sum(quota.values()) - len(chosen)
    if short > 0:
        rest = sorted(i for g, ids in candidates.items() if g in quota for i in ids if i not in chosen)
        rng.shuffle(rest)
        chosen += rest[:short]
    return chosen


def bin_judge(metric: str, score: float | None) -> str | None:
    if score is None:
        return None
    hi, mid = (0.9, 0.4) if metric == "J1" else (0.8, 0.4)
    return "1" if score >= hi else ("0.5" if score >= mid else "0")


def _evidence_digest(tr: TraceRecord, limit: int = 6, chars: int = 350) -> str:
    out = []
    for ch in tr.retrieved_chunks[:limit]:
        tag = "[KB]" if (ch.tool_name == "search_knowledge" or ch.scope == "knowledge") else "[HỒ SƠ]"
        out.append(f"{tag} tr.{ch.page}: {' '.join(ch.content.split())[:chars]}")
    calc = [f"calculate -> {tc.output_text[:120]}" for tc in tr.tool_calls if tc.tool_name == "calculate" and tc.output_text]
    return "\n".join(out + calc[:4])


def export(runs: list[str], runs_dir: Path, golden: GoldenDataset, out: Path, n_per_run: int, seed: int) -> dict[str, Any]:
    q_map = {q.id: q for q in golden.questions}
    rng = random.Random(seed)
    quota = dict(QUOTA)
    scale = n_per_run / sum(QUOTA.values())
    if scale != 1:
        quota = {g: max(1, round(v * scale)) for g, v in QUOTA.items()}
    rows: list[dict[str, Any]] = []
    key: list[dict[str, Any]] = []
    for run in runs:
        traces = {(t.question_id, t.run_idx): t for t in _read_jsonl(runs_dir / run / "traces.jsonl", TraceRecord)}
        judges = {(j.question_id, j.run_idx): j for j in _read_jsonl(runs_dir / run / "judge_scores.jsonl", JudgeScoreRecord)}
        cand: dict[str, list[str]] = {}
        for (qid, ridx), tr in traces.items():
            q = q_map.get(qid)
            if q is None or q.group not in quota or ridx != 0 or not (tr.final_answer or "").strip() or (qid, ridx) not in judges:
                continue
            cand.setdefault(q.group, []).append(qid)
        for qid in stratified_sample(cand, quota, rng):
            rows.append({"run": run, "qid": qid})
    rng.shuffle(rows)  # blinding: model order is not recoverable from the sample order
    form_rows: list[dict[str, Any]] = []
    for i, r in enumerate(rows, start=1):
        sid = f"S{i:02d}"
        q = q_map[r["qid"]]
        tr = {(t.question_id, t.run_idx): t for t in _read_jsonl(runs_dir / r["run"] / "traces.jsonl", TraceRecord)}[(r["qid"], 0)]
        jr = {(j.question_id, j.run_idx): j for j in _read_jsonl(runs_dir / r["run"] / "judge_scores.jsonl", JudgeScoreRecord)}[(r["qid"], 0)]
        j1 = jr.j1_correctness.final_score if jr.j1_correctness else None
        j2 = jr.j2_faithfulness.final_score if jr.j2_faithfulness else None
        j8 = jr.j8_finding_recall
        j8_findings: dict[str, str] = {}
        if j8 and j8.primary and not j8.primary.error:
            j8_findings = {str(f.get("id")): str(f.get("verdict")).lower() for f in (j8.primary.raw_json.get("findings") or [])}
        key.append(
            {
                "sample_id": sid,
                "run": r["run"],
                "question_id": r["qid"],
                "group": q.group,
                "judge_j1": j1,
                "judge_j2": j2,
                "judge_j8": j8.final_score if j8 else None,
                "judge_j8_findings": j8_findings,
            }
        )
        form_rows.append(
            {
                "sample_id": sid,
                "group": q.group,
                "question": q.question,
                "gold_answer": q.gold_answer,
                "gold_facts": "\n".join(f"- [{'bắt buộc' if f.required else 'phụ'}] {f.text}" for f in q.gold_facts),
                "expected_findings": "\n".join(
                    f"- {f.id} ({f.severity}, {f.expected_behavior}): {f.pass_criteria}" for f in q.expected_findings
                ),
                "final_answer": tr.final_answer,
                "evidence_digest": _evidence_digest(tr),
                "j1_human": "",
                "j2_human": "",
                **{c: "" for c in FINDING_COLS},
            }
        )
    out.mkdir(parents=True, exist_ok=True)
    cols = list(form_rows[0].keys()) if form_rows else []
    with (out / "calibration_form.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(form_rows)
    (out / "calibration_key.json").write_text(json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "README_calibration.md").write_text(_README, encoding="utf-8")
    return {"n": len(form_rows), "by_group": _count(key, "group"), "by_run": _count(key, "run")}


def _count(items: list[dict[str, Any]], k: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for it in items:
        out[it[k]] = out.get(it[k], 0) + 1
    return out


_README = """# Hướng dẫn chấm tay (hiệu chỉnh judge)

Mở `calibration_form.csv` (Excel/Sheets, UTF-8). Mỗi dòng là một câu trả lời của hệ thống (đã ẩn tên model và điểm judge).
Chấm KHÔNG nhìn điểm judge. Điền các cột:

- `j1_human` (đúng so với đáp án): `1` = mọi fact bắt buộc đúng (số đúng theo độ chính xác hiển thị, đúng thực thể/kỳ);
  `0.5` = đúng một phần (thiếu fact bắt buộc, hoặc có fact sai nhưng ý chính đúng); `0` = sai hoặc không trả lời.
- `j2_human` (trung thực so với bằng chứng): `1` = mọi khẳng định đều có trong `evidence_digest`/kết quả tool;
  `0.5` = một số khẳng định không có căn cứ; `0` = phần lớn không có căn cứ/bịa. `evidence_digest` chỉ là trích đoạn;
  nếu cần, đối chiếu thêm trace gốc.
- `F1`..`F8` (chỉ với câu có `expected_findings`): `found` / `partial` / `missed`. Với phát hiện `explain_not_flag`
  (ví dụ F6): nếu câu trả lời gắn cờ gian lận/sai lệch thì chấm `missed`. Để trống cột F không áp dụng.

Chấm xong lưu lại (giữ nguyên tên file và cột), rồi chạy:
`python -m evals.tools.human_calibration kappa --out <thư mục này>`
"""


# ------------------------------------------------------------------------- agreement


def weighted_kappa(a: list[str], b: list[str], levels: tuple[str, ...] = LEVELS_3) -> float | None:
    """Quadratic-weighted Cohen's kappa for ordinal labels (levels ordered)."""
    n = len(a)
    if n == 0 or n != len(b):
        return None
    k = len(levels)
    idx = {lv: i for i, lv in enumerate(levels)}
    if any(x not in idx for x in a) or any(x not in idx for x in b):
        return None
    obs = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b, strict=True):
        obs[idx[x]][idx[y]] += 1.0 / n
    ra = [sum(obs[i]) for i in range(k)]
    cb = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    w = [[((i - j) / (k - 1)) ** 2 for j in range(k)] for i in range(k)]
    num = sum(w[i][j] * obs[i][j] for i in range(k) for j in range(k))
    den = sum(w[i][j] * ra[i] * cb[j] for i in range(k) for j in range(k))
    if den == 0:
        return 1.0 if num == 0 else None
    return round(1.0 - num / den, 4)


def _agree(a: list[str], b: list[str]) -> float | None:
    return round(sum(1 for x, y in zip(a, b, strict=True) if x == y) / len(a), 4) if a else None


def _norm_level(v: str) -> str | None:
    v = (v or "").strip().replace(",", ".")
    if v in ("1", "1.0"):
        return "1"
    if v in ("0.5", ".5"):
        return "0.5"
    if v in ("0", "0.0"):
        return "0"
    return None


def kappa_report(out: Path) -> dict[str, Any]:
    key = {k["sample_id"]: k for k in json.loads((out / "calibration_key.json").read_text(encoding="utf-8"))}
    with (out / "calibration_form.csv").open("r", encoding="utf-8-sig", newline="") as fh:
        form = list(csv.DictReader(fh))
    res: dict[str, Any] = {}
    for metric, col, jk in (("J1", "j1_human", "judge_j1"), ("J2", "j2_human", "judge_j2")):
        pairs = []
        cont_h: list[float] = []
        cont_j: list[float] = []
        for r in form:
            h = _norm_level(r.get(col, ""))
            jv = key[r["sample_id"]].get(jk)
            jb = bin_judge(metric, jv)
            if h is None or jb is None:
                continue
            pairs.append((jb, h))
            cont_h.append(float(h))
            cont_j.append(float(jv))
        j_lab = [p[0] for p in pairs]
        h_lab = [p[1] for p in pairs]
        res[metric] = {
            "n": len(pairs),
            "kappa_unweighted": cohens_kappa(j_lab, h_lab) if pairs else None,
            "kappa_quadratic": weighted_kappa(j_lab, h_lab),
            "raw_agreement": _agree(j_lab, h_lab),
            "spearman_continuous": spearman_corr(cont_j, cont_h) if len(pairs) >= 3 else None,
        }
    # J8: per-finding verdict agreement (3 ordered levels) + score-level correlation
    jl: list[str] = []
    hl: list[str] = []
    order = ("missed", "partial", "found")
    for r in form:
        jf = key[r["sample_id"]].get("judge_j8_findings") or {}
        for fid in FINDING_COLS:
            h = (r.get(fid) or "").strip().lower()
            if h in order and fid in jf and jf[fid] in order:
                hl.append(h)
                jl.append(jf[fid])
    res["J8"] = {
        "n_findings": len(hl),
        "kappa_unweighted": cohens_kappa(jl, hl) if hl else None,
        "kappa_quadratic": weighted_kappa(jl, hl, order),
        "raw_agreement": _agree(jl, hl),
    }
    by_run: dict[str, dict[str, float]] = {}
    for r in form:
        h = _norm_level(r.get("j1_human", ""))
        k = key[r["sample_id"]]
        if h is not None and k.get("judge_j1") is not None:
            by_run.setdefault(k["run"], {"human": 0.0, "judge": 0.0, "n": 0.0})
            by_run[k["run"]]["human"] += float(h)
            by_run[k["run"]]["judge"] += float(k["judge_j1"])
            by_run[k["run"]]["n"] += 1
    res["J1_mean_by_run"] = {
        run: {"human_mean": round(v["human"] / v["n"], 3), "judge_mean": round(v["judge"] / v["n"], 3), "n": int(v["n"])}
        for run, v in by_run.items()
    }
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("--runs", nargs="+", required=True)
    e.add_argument("--runs-dir", default=str(EVALS_DIR / "runs"))
    e.add_argument("--golden", default=str(EVALS_DIR / "golden" / "golden_set.json"))
    e.add_argument("--out", default=str(EVALS_DIR / "reports" / "calibration"))
    e.add_argument("--n-per-run", type=int, default=15)
    e.add_argument("--seed", type=int, default=20261202)
    k = sub.add_parser("kappa")
    k.add_argument("--out", default=str(EVALS_DIR / "reports" / "calibration"))
    args = ap.parse_args()
    if args.cmd == "export":
        info = export(args.runs, Path(args.runs_dir), load_golden_dataset(Path(args.golden)), Path(args.out), args.n_per_run, args.seed)
        print(json.dumps(info, ensure_ascii=False, indent=2))
        print(f"[OK] form: {Path(args.out) / 'calibration_form.csv'} (blinded). Fill j1_human / j2_human / F1..F8, then run `kappa`.")
    else:
        print(json.dumps(kappa_report(Path(args.out)), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
