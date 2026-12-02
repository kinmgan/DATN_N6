"""Gop nhieu run (chay lai loi ha tang) thanh MOT run cuoi (G5).

Voi moi question_id lay luot hoan tat (khong error_message, turn_status COMPLETED hoac OUT_OF_SCOPE (cong y dinh tu choi),
co final_answer) cua run MOI NHAT theo thu tu cac run nguon truyen vao.
Khong sua/xoa run goc. Nguon tung cau ghi trong manifest.json (merge.sources).

Vi du:
  python -m evals.tools.merge_runs --out qwen3_v2_final \
     --runs qwen3_v2 qwen3_v2_rerun1 ... qwen3_v2_rerun5
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

RUNS = Path(__file__).resolve().parents[1] / "runs"


def _rows(run: str) -> list[dict]:
    p = RUNS / run / "traces.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def _ok(r: dict) -> bool:
    return (
        not r.get("error_message")
        and r.get("turn_status") in ("COMPLETED", "OUT_OF_SCOPE")
        and bool((r.get("final_answer") or "").strip())
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--note", default="")
    a = ap.parse_args()

    chosen: dict[str, tuple[str, dict]] = {}
    history: dict[str, list[dict]] = {}
    for run in a.runs:
        for r in _rows(run):
            qid = r["question_id"]
            history.setdefault(qid, []).append(
                {
                    "run": run,
                    "ok": _ok(r),
                    "error": (r.get("error_message") or "")[:120] or None,
                    "turn_status": r.get("turn_status"),
                }
            )
            if _ok(r):
                chosen[qid] = (run, r)

    base = json.loads((RUNS / a.runs[0] / "manifest.json").read_text(encoding="utf-8"))
    qids = base["question_ids"]
    missing = [q for q in qids if q not in chosen]
    if missing:
        print("THIEU:", missing)
        return 1

    out = RUNS / a.out
    out.mkdir(parents=True, exist_ok=True)
    with (out / "traces.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for q in qids:
            f.write(json.dumps(chosen[q][1], ensure_ascii=False) + "\n")

    sources = {q: chosen[q][0] for q in qids}
    reruns = {
        q: h for q, h in history.items() if len(h) > 1 or not h[0]["ok"]
    }
    manifest = dict(base)
    manifest["run_tag"] = a.out
    manifest["note"] = (
        (a.note + " | ") if a.note else ""
    ) + f"Run gop tu {len(a.runs)} run nguon; chon luot COMPLETED moi nhat moi cau."
    manifest["merge"] = {
        "created_at": datetime.now(UTC).isoformat(),
        "source_runs": a.runs,
        "sources": sources,
        "rerun_reasons": {
            q: [
                f"{x['run']}: {'OK' if x['ok'] else (x['error'] or x['turn_status'])}"
                for x in h
            ]
            for q, h in reruns.items()
        },
        "caveats": [
            "Chi chay lai luot loi ha tang (401 token het han, 429/timeout provider, ReadTimeout client); khong chay lai vi ket qua xau.",
            "Timeout client 180s -> 600s (EVAL_REQUEST_TIMEOUT_S) cho cac cau C41-C44, D45, E51 o rerun5.",
            "Cac lan chay lai dung cung cau hinh server (cong 8765); latency cac cau chay lai co the khac dieu kien (tai provider, thoi diem).",
        ],
    }
    manifest["total_planned_runs"] = len(qids)
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    from collections import Counter

    print("OK", len(qids), "cau; nguon:", dict(Counter(sources.values())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
