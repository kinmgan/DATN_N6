"""G4.7 — model-independent retrieval evaluation with qrels derived from the golden set (no LLM, no manual labels).

For every golden question that has document evidence, one (question, tool) pair is evaluated:
  * workspace evidence -> `search_documents` (case-file chunks), knowledge evidence -> `search_knowledge` (KB chunks)
  * query   = the question text (a fixed proxy of what the agent asks; the agent's own rewritten queries are scored by RET in Table 2)
  * qrels   = a retrieved chunk is RELEVANT to an evidence when it sits in one of the evidence's acceptable locations
              (document + page) and contains every `must_contain_all` string (and one of `must_contain_any`)
  * metrics = Recall@{1,3,5,8,20} (share of the question's evidences found in the top-k), nDCG@8 (binary gain, every
              relevant chunk counts), MRR, Hit@8 — reported separately per tool and per group.

Because it does not depend on Qwen/Gemma, it isolates retriever (chunking + embedding + hybrid ranking) errors from model errors.

Needs Postgres + the embedding API. Run (repo root):
    backend/.venv/Scripts/python.exe -m evals.tools.retrieval_qrels --out <dir>
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import statistics
import sys
import uuid
from pathlib import Path
from typing import Any

from evals.config import EVALS_DIR, REPO_ROOT
from evals.metrics_code import _texts_satisfy, normalize_for_match
from evals.schemas import GoldenDataset, GoldEvidence
from evals.validate import load_golden_dataset

KS = (1, 3, 5, 8, 20)
TOOL_OF = {"workspace": "search_documents", "knowledge": "search_knowledge"}


def chunk_relevant(ev: GoldEvidence, doc_cids: dict[str, str | None], chunk: dict[str, Any]) -> bool:
    """Binary relevance of one retrieved chunk (dict with content_id, page_number, quote) to one evidence."""
    cid = str(chunk.get("content_id") or "").lower()
    page = chunk.get("page_number")
    ok_loc = False
    for loc in ev.effective_locations():
        loc_cid = (doc_cids.get(loc.doc_ref or "") or "").lower() or None
        if loc_cid is not None and cid and cid != loc_cid:
            continue
        if loc.page is not None and page is not None and int(page) != int(loc.page):
            continue
        ok_loc = True
        break
    return ok_loc and _texts_satisfy(ev, normalize_for_match(str(chunk.get("quote") or chunk.get("content") or "")))


def ndcg_at_k(rels: list[int], n_relevant_total: int, k: int = 8) -> float:
    """Binary-gain nDCG@k; `n_relevant_total` = number of relevant chunks that exist (ideal DCG uses min(k, total))."""
    dcg = sum(r / math.log2(i + 2) for i, r in enumerate(rels[:k]))
    ideal_n = min(k, max(n_relevant_total, sum(rels[:k])))
    idcg = sum(1.0 / math.log2(i + 2) for i in range(ideal_n))
    return round(dcg / idcg, 4) if idcg > 0 else 0.0


def score_query(evs: list[GoldEvidence], doc_cids: dict[str, str | None], ranked: list[dict[str, Any]]) -> dict[str, Any]:
    """Metrics for one (question, tool) given the ranked chunk list (best first, up to 20)."""
    per_ev_rank: dict[str, int | None] = {}
    rel_flags = [0] * len(ranked)
    for ev in evs:
        rank = None
        for i, ch in enumerate(ranked, start=1):
            if chunk_relevant(ev, doc_cids, ch):
                rel_flags[i - 1] = 1
                if rank is None:
                    rank = i
        per_ev_rank[ev.id] = rank
    out: dict[str, Any] = {"evidence_rank": per_ev_rank}
    for k in KS:
        out[f"recall@{k}"] = round(sum(1 for r in per_ev_rank.values() if r is not None and r <= k) / len(evs), 4)
    out["hit@8"] = 1.0 if all(r is not None and r <= 8 for r in per_ev_rank.values()) else 0.0
    ranks = [r for r in per_ev_rank.values() if r is not None]
    out["mrr"] = round(1.0 / min(ranks), 4) if ranks else 0.0
    # Relevant chunks that exist but fell outside the list are unknown -> ideal DCG assumes at least len(evs) relevant chunks.
    out["ndcg@8"] = ndcg_at_k(rel_flags, max(len(evs), sum(rel_flags)), 8)
    return out


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    keys = [f"recall@{k}" for k in KS] + ["hit@8", "mrr", "ndcg@8"]
    res: dict[str, Any] = {"n": len(rows)}
    for k in keys:
        vals = [r[k] for r in rows if r.get(k) is not None]
        res[k] = round(statistics.mean(vals), 4) if vals else None
    return res


def build_pairs(dataset: GoldenDataset) -> list[tuple[str, str, list[GoldEvidence]]]:
    """(question id, tool, evidences) for every question with document evidence, one entry per domain."""
    pairs: list[tuple[str, str, list[GoldEvidence]]] = []
    for q in dataset.questions:
        for source, tool in TOOL_OF.items():
            evs = [e for e in q.gold_evidence if e.source == source]
            if evs:
                pairs.append((q.id, tool, evs))
    return pairs


async def run(out: Path | None, top_k: int = 20) -> dict[str, Any]:
    sys.path.insert(0, str(REPO_ROOT / "backend"))
    from app.infrastructure.database import dispose_engine, session_scope
    from app.modules import registry  # noqa: F401
    from app.modules.investigation.tools.hybrid_search import (
        execute_hybrid_search,
        resolve_knowledge_content_meta_map,
        resolve_workspace_content_meta_map,
    )

    dataset = load_golden_dataset(EVALS_DIR / "golden" / "golden_set.json")
    q_map = {q.id: q for q in dataset.questions}
    doc_cids = {k: d.resolved_content_id for k, d in dataset.workspace_ref.documents.items()}
    ws_id = uuid.UUID(dataset.workspace_ref.workspace_id)
    rows: list[dict[str, Any]] = []
    try:
        async with session_scope() as session:
            ws_map = await resolve_workspace_content_meta_map(session, workspace_id=ws_id)
            kb_map = await resolve_knowledge_content_meta_map(session)
            for qid, tool, evs in build_pairs(dataset):
                is_ws = tool == "search_documents"
                results, _ = await execute_hybrid_search(
                    session,
                    query=q_map[qid].question,
                    content_meta_map=ws_map if is_ws else kb_map,
                    top_k=top_k,
                    enable_accounting_expansion=is_ws,
                    enable_financial_signals=is_ws,
                    enable_legal_signals=not is_ws,
                )
                sc = score_query(evs, doc_cids, list(results)[:top_k])
                rows.append({"question_id": qid, "group": q_map[qid].group, "tool": tool, "n_evidence": len(evs), **sc})
    finally:
        await dispose_engine()
    report = {"n_pairs": len(rows), "per_tool": {}, "per_tool_group": {}, "rows": rows}
    for tool in TOOL_OF.values():
        sub = [r for r in rows if r["tool"] == tool]
        report["per_tool"][tool] = summarize(sub)
        for g in sorted({r["group"] for r in sub}):
            report["per_tool_group"][f"{tool}|{g}"] = summarize([r for r in sub if r["group"] == g])
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
        (out / "retrieval_qrels.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        (out / "retrieval_qrels.md").write_text(render(report), encoding="utf-8")
    return report


def render(report: dict[str, Any]) -> str:
    cols = [f"recall@{k}" for k in KS] + ["hit@8", "mrr", "ndcg@8"]
    lines = [
        "# Retrieval độc lập model — qrels từ golden v2 (query = câu hỏi)",
        "",
        f"- {report['n_pairs']} cặp (câu hỏi, tool). Liên quan = chunk đúng tài liệu/trang và chứa đủ chuỗi bắt buộc của evidence.",
        "",
        "| Tool | Nhóm | n | " + " | ".join(cols) + " |",
        "| :--- | :--- | :---: | " + " | ".join(":---:" for _ in cols) + " |",
    ]
    for tool, s in report["per_tool"].items():
        lines.append(f"| {tool} | tất cả | {s['n']} | " + " | ".join("N/A" if s[c] is None else f"{s[c]:.3f}" for c in cols) + " |")
    for key, s in report["per_tool_group"].items():
        tool, g = key.split("|")
        lines.append(f"| {tool} | {g} | {s['n']} | " + " | ".join("N/A" if s[c] is None else f"{s[c]:.3f}" for c in cols) + " |")
    lines += ["", "Các cặp trượt Hit@8: " + (", ".join(f"{r['question_id']}/{r['tool']}" for r in report["rows"] if r["hit@8"] < 1.0) or "không có")]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=None)
    ap.add_argument("--top-k", type=int, default=20)
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    rep = asyncio.run(run(Path(args.out) if args.out else None, args.top_k))
    print(render(rep))
