"""CHK-01..03 tách theo nhóm tài liệu (G1.3): DHC cũ (7), DHC mới (6), KB đang hiệu lực. Ghi chunk_audit_v2_breakdown.json."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import asyncpg

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from evals.config import EvalSettings  # noqa: E402
from evals.metrics_code import audit_chunks_records  # noqa: E402

WS = "273b911a-d786-4ed9-b490-c6d3c2038256"
NEW_TITLES = ("6 tháng 2026", "Nghị quyết HĐQT số", "ĐHĐCĐ thường niên 2026", "phương án trả nợ")


async def main() -> None:
    s = EvalSettings()
    conn = await asyncpg.connect(s.asyncpg_dsn, timeout=10)
    try:
        docs = await conn.fetch("select content_id::text cid, doc_title from source_documents where workspace_id=$1::uuid and content_id is not null", WS)
        kb = await conn.fetch(
            "select content_id::text cid, title from knowledge_document_versions where (effective_date is null or effective_date<=current_date) and (expiry_date is null or expiry_date>=current_date)")
        groups: dict[str, list[str]] = {"dhc_old_7": [], "dhc_new_6": [], "kb_active": [r["cid"] for r in kb]}
        for r in docs:
            is_new = any(t in r["doc_title"] for t in NEW_TITLES)
            groups["dhc_new_6" if is_new else "dhc_old_7"].append(r["cid"])
        groups["dhc_all_13"] = groups["dhc_old_7"] + groups["dhc_new_6"]
        out = {}
        for name, cids in groups.items():
            rows = await conn.fetch(
                "select chunk_id::text, content_id::text, chunk_text, page_number, paragraph_index, bounding_boxes from document_chunks where content_id = any($1::uuid[])", cids)
            rep = audit_chunks_records([dict(r) for r in rows], max_chars=s.chunk_max_chars, max_chars_tolerance=s.chunk_max_chars_tolerance)
            d = rep.model_dump()
            d["n_documents"] = len(cids)
            out[name] = d
            print(f"{name}: docs={len(cids)} chunks={d['total_chunks']} CHK01={d['chk01_rate']} CHK02={d['chk02_rate']} CHK03={d['chk03_rate']} table_chunks={d['table_chunks_total']}")
        p = s.reports_dir / "chunk_audit_v2_breakdown.json"
        p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print("saved", p)
    finally:
        await conn.close()


asyncio.run(main())
