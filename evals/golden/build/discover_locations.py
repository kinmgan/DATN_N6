"""Khám phá vị trí evidence cho golden set (G3.1, evaluation v2).

Với mỗi evidence (`must_contain_all` [+ `must_contain_any`]) quét TOÀN BỘ `document_chunks` của workspace + KB đang
hiệu lực và liệt kê mọi (content_id, page) mà văn bản ghép của các chunk cùng trang chứa đủ chuỗi cần có — đúng cách
`validate --check-db` và `metrics_code._match_gold_evidence` đối chiếu (chuẩn hoá: chữ thường, bỏ dấu phân cách nghìn
giữa các chữ số, gộp khoảng trắng). Người duyệt chọn/loại vị trí; `build_golden.py` dùng hàm `find_locations`.

Cảnh báo:
  - chuỗi số quá ngắn (< 5 chữ số sau chuẩn hoá) -> dễ khớp nhầm;
  - chuỗi khớp > MAX_LOCATIONS vị trí -> không đặc trưng.

Chạy (repo root, dùng backend/.venv):
  python evals/golden/build/discover_locations.py --must "3.631.039.418.696" "393.088.335.567" [--any "Doanh thu thuần"] [--scope all]
  python evals/golden/build/discover_locations.py --golden evals/golden/golden_set.json [--questions A01 C22] [--json out.json]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import asyncpg  # noqa: E402

from evals.config import EvalSettings  # noqa: E402
from evals.metrics_code import contains_term, normalize_for_match  # noqa: E402

MAX_LOCATIONS = 10
MIN_NUMERIC_DIGITS = 5
WORKSPACE_ID = "273b911a-d786-4ed9-b490-c6d3c2038256"


@dataclass
class Corpus:
    """`pages[(cid, page)]` = chunk texts (đã chuẩn hoá); `titles[cid]` = tiêu đề; `scope[cid]` = workspace|knowledge."""

    pages: dict[tuple[str, int | None], list[str]] = field(default_factory=dict)
    titles: dict[str, str] = field(default_factory=dict)
    scope: dict[str, str] = field(default_factory=dict)


@dataclass
class Hit:
    content_id: str
    title: str
    scope: str
    page: int | None
    single_chunk: bool  # True nếu một chunk đơn lẻ đã chứa đủ chuỗi (không phải ghép nhiều chunk cùng trang)


async def load_corpus(settings: EvalSettings | None = None, workspace_id: str = WORKSPACE_ID) -> Corpus:
    settings = settings or EvalSettings()
    conn = await asyncpg.connect(settings.asyncpg_dsn, timeout=10.0)
    try:
        corpus = Corpus()
        ws = await conn.fetch(
            "SELECT content_id::text AS cid, doc_title FROM source_documents "
            "WHERE workspace_id = $1::uuid AND content_id IS NOT NULL",
            workspace_id,
        )
        kb = await conn.fetch(
            """
            SELECT content_id::text AS cid, title FROM knowledge_document_versions
            WHERE (effective_date IS NULL OR effective_date <= CURRENT_DATE)
              AND (expiry_date IS NULL OR expiry_date >= CURRENT_DATE)
            """
        )
        for r in ws:
            corpus.titles[r["cid"].lower()] = r["doc_title"]
            corpus.scope[r["cid"].lower()] = "workspace"
        for r in kb:
            corpus.titles[r["cid"].lower()] = r["title"]
            corpus.scope[r["cid"].lower()] = "knowledge"
        rows = await conn.fetch(
            "SELECT content_id::text AS cid, page_number, chunk_text FROM document_chunks "
            "WHERE content_id = ANY($1::uuid[])",
            list(corpus.titles),
        )
        for r in rows:
            key = (r["cid"].lower(), r["page_number"])
            corpus.pages.setdefault(key, []).append(normalize_for_match(r["chunk_text"] or ""))
        return corpus
    finally:
        await conn.close()


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def string_warnings(strings: list[str]) -> list[str]:
    out: list[str] = []
    for s in strings:
        norm = normalize_for_match(s)
        if re.fullmatch(r"[\d\s.,%-]+", norm) and 0 < len(_digits(norm)) < MIN_NUMERIC_DIGITS:
            out.append(f"chuỗi số quá ngắn ({len(_digits(norm))} chữ số): '{s}'")
    return out


def _satisfies(must_all: list[str], must_any: list[str], text_norm: str) -> bool:
    all_ok = all(contains_term(normalize_for_match(s), text_norm) for s in must_all)
    any_ok = (not must_any) or any(contains_term(normalize_for_match(s), text_norm) for s in must_any)
    return all_ok and any_ok


def find_locations(
    corpus: Corpus,
    must_all: list[str],
    must_any: list[str] | None = None,
    scope: str = "all",
    docs: set[str] | None = None,
) -> list[Hit]:
    """Mọi (content_id, page) có văn bản ghép các chunk cùng trang thoả `must_all` (và `must_any` nếu có)."""
    must_any = must_any or []
    hits: list[Hit] = []
    for (cid, page), chunks in corpus.pages.items():
        sc = corpus.scope.get(cid, "workspace")
        if scope != "all" and sc != scope:
            continue
        if docs is not None and cid not in docs:
            continue
        joined = "\n".join(chunks)
        if not _satisfies(must_all, must_any, joined):
            continue
        single = any(_satisfies(must_all, must_any, c) for c in chunks)
        hits.append(Hit(cid, corpus.titles.get(cid, "?"), sc, page, single))
    hits.sort(key=lambda h: (h.scope, h.title, h.page if h.page is not None else -1))
    return hits


def describe(hits: list[Hit]) -> str:
    return "\n".join(
        f"  - [{h.scope}] {h.title[:70]} | cid={h.content_id[:8]} | page={h.page} | {'1 chunk' if h.single_chunk else 'ghép chunk'}"
        for h in hits
    )


def _evidence_scope(source: str) -> str | None:
    return {"workspace": "workspace", "knowledge": "knowledge"}.get(source)


def audit_golden(path: Path, corpus: Corpus, only: set[str] | None = None, scoped: bool = True) -> dict[str, Any]:
    """So `locations` khai báo trong golden với vị trí thực sự tìm được; báo thiếu/thừa và chuỗi yếu.

    `scoped=True` (mặc định): chỉ quét các tài liệu xuất hiện trong `locations` của evidence (một số evidence cố ý giới hạn
    ở một tài liệu, VD GCN ĐKDN, vì chuỗi như tên người đại diện xuất hiện ở rất nhiều tài liệu khác)."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    docs = raw["workspace_ref"]["documents"]
    key_by_cid = {(d.get("content_id") or "").lower(): k for k, d in docs.items() if d.get("content_id")}
    report: dict[str, Any] = {}
    for q in raw["questions"]:
        if only and q["id"] not in only:
            continue
        for ev in q.get("gold_evidence", []):
            scope = _evidence_scope(ev["source"])
            if scope is None:
                continue
            must_all = ev.get("must_contain_all", [])
            must_any = ev.get("must_contain_any", [])
            decl_cids = {docs[loc["doc_ref"]]["content_id"].lower() for loc in (ev.get("locations") or []) if loc.get("doc_ref") in docs}
            hits = find_locations(corpus, must_all, must_any, scope=scope, docs=decl_cids if (scoped and decl_cids) else None)
            found = {(key_by_cid.get(h.content_id, h.content_id), h.page) for h in hits}
            declared = {(loc.get("doc_ref"), loc.get("page")) for loc in (ev.get("locations") or [])}
            # page=None nghĩa là "trang bất kỳ" -> coi như phủ mọi page của doc đó
            missing = {d for d in declared if not any(d[0] == f[0] and (d[1] is None or d[1] == f[1]) for f in found)}
            extra = {f for f in found if not any(f[0] == d[0] and (d[1] is None or d[1] == f[1]) for d in declared)}
            warns = []
            if len(hits) > MAX_LOCATIONS:
                warns.append(f"khớp {len(hits)} vị trí (> {MAX_LOCATIONS}): chuỗi không đặc trưng")
            if not hits:
                warns.append("KHÔNG tìm thấy vị trí nào trong DB")
            report[f"{q['id']}:{ev['id']}"] = {
                "n_hits": len(hits),
                "declared_but_missing": sorted(map(str, missing)),
                "found_but_undeclared": sorted(map(str, extra)),
                "warnings": warns,
                # cảnh báo từng chuỗi (tham khảo): evidence vẫn đặc trưng nếu có chuỗi >= 5 chữ số hoặc chuỗi chữ dài
                "advisory": string_warnings(must_all),
            }
    return report


async def _amain(args: argparse.Namespace) -> int:
    corpus = await load_corpus()
    if args.must:
        for w in string_warnings(args.must):
            print("CẢNH BÁO:", w)
        hits = find_locations(corpus, args.must, args.any or [], scope=args.scope)
        print(f"{len(hits)} vị trí:")
        print(describe(hits))
        if len(hits) > MAX_LOCATIONS:
            print(f"CẢNH BÁO: khớp > {MAX_LOCATIONS} vị trí (chuỗi không đặc trưng)")
        return 0
    if args.golden:
        report = audit_golden(Path(args.golden), corpus, set(args.questions) if args.questions else None, scoped=not args.unscoped)
        bad = {k: v for k, v in report.items() if v["declared_but_missing"] or v["warnings"] or v["found_but_undeclared"]}
        for k, v in report.items():
            flag = "!!" if k in bad else "ok"
            adv = f" advisory={v['advisory']}" if v["advisory"] else ""
            print(f"[{flag}] {k}: hits={v['n_hits']} missing={v['declared_but_missing']} extra={v['found_but_undeclared']} warn={v['warnings']}{adv}")
        if args.json:
            Path(args.json).write_text(json.dumps({k: v for k, v in report.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
        return 1 if bad else 0
    print("Cần --must hoặc --golden")
    return 2


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--must", nargs="+", help="must_contain_all")
    ap.add_argument("--any", nargs="+", help="must_contain_any")
    ap.add_argument("--scope", default="all", choices=["all", "workspace", "knowledge"])
    ap.add_argument("--golden", help="kiểm toàn bộ evidence trong golden")
    ap.add_argument("--questions", nargs="+")
    ap.add_argument("--unscoped", action="store_true", help="--golden: quét toàn corpus thay vì chỉ các tài liệu đã khai báo")
    ap.add_argument("--json")
    return asyncio.run(_amain(ap.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
