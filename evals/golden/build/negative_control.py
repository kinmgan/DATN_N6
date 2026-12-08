"""Negative control tự động cho golden (G3.1): đưa lỗi có chủ đích vào bản sao của golden và kiểm `validate` PHẢI bắt.

Các lỗi được tiêm (mỗi lỗi một bản sao, validate --strict [--check-db]):
  1. fact_one_dong        sửa 1 đồng ở numeric.value của một fact VND       -> fact không truy được về nguồn (cần DB)
  2. evidence_one_dong    sửa 1 chữ số ở must_contain_all của evidence      -> must_contain không có trong DB (cần DB)
  3. calc_wrong           sai calc.expected                                  -> lỗi calc
  4. must_contain_wrong   sai chuỗi must_contain của evidence KB             -> không có trong DB (cần DB)
  5. seed_field_wrong     sai tên field của evidence CIC                    -> field không có trong seed
  6. seed_value_wrong     sai expect_contains của evidence CIC              -> giá trị không khớp seed
  7. t24_field_wrong      sai tên field của evidence T24                    -> field không có trong seed
  8. wrong_page           đổi trang trong locations                         -> vị trí không chứa chuỗi (cần DB)
  9. unknown_doc_ref      doc_ref không tồn tại                             -> lỗi doc_ref
 10. knowledge_wrong_tool evidence KB nhưng expected_tools thiếu search_knowledge -> lỗi schema (golden >= 2.0)
 11. group_count          bớt một câu nhóm E                                -> strict count lỗi
 12. missing_findings     xoá expected_findings của câu E                   -> lỗi nhóm E

Chạy: backend/.venv/Scripts/python.exe evals/golden/build/negative_control.py [--golden path] [--no-db]
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from evals.config import EvalSettings  # noqa: E402
from evals.validate import ValidationResult, validate_golden_dataset, verify_evidence_against_db  # noqa: E402

DEFAULT_GOLDEN = REPO_ROOT / "evals" / "golden" / "golden_set.json"


def _q(g: dict[str, Any], qid: str) -> dict[str, Any]:
    return next(q for q in g["questions"] if q["id"] == qid)


def _ev(q: dict[str, Any], eid: str) -> dict[str, Any]:
    return next(e for e in q["gold_evidence"] if e["id"] == eid)


def m_fact_one_dong(g: dict[str, Any]) -> None:
    f = next(f for f in _q(g, "A01")["gold_facts"] if f["id"] == "f1")
    f["numeric"]["value"] += 1


def m_evidence_one_dong(g: dict[str, Any]) -> None:
    ev = _ev(_q(g, "A31"), "e1")
    ev["must_contain_all"][0] = "148.185.978.130"


def m_calc_wrong(g: dict[str, Any]) -> None:
    _q(g, "E48")["calc"][3]["expected"] += 1


def m_must_contain_wrong(g: dict[str, Any]) -> None:
    _ev(_q(g, "B38"), "e1")["must_contain_all"][0] = "POL-DOC-993"


def m_seed_field_wrong(g: dict[str, Any]) -> None:
    _ev(_q(g, "B10"), "e1")["field"] = "credit_scoree"


def m_seed_value_wrong(g: dict[str, Any]) -> None:
    _ev(_q(g, "B10"), "e1")["expect_contains"] = ["786"]


def m_t24_field_wrong(g: dict[str, Any]) -> None:
    _ev(_q(g, "B12"), "e1")["field"] = "total_balances"


def m_wrong_page(g: dict[str, Any]) -> None:
    ev = _ev(_q(g, "A03"), "e1")
    ev["locations"] = [{"doc_ref": "bctn_2025", "page": 47}]


def m_unknown_doc_ref(g: dict[str, Any]) -> None:
    _ev(_q(g, "A31"), "e1")["locations"] = [{"doc_ref": "tai_lieu_khong_ton_tai", "page": 7}]


def m_knowledge_wrong_tool(g: dict[str, Any]) -> None:
    _q(g, "B36")["expected_tools"] = ["search_documents"]


def m_group_count(g: dict[str, Any]) -> None:
    g["questions"] = [q for q in g["questions"] if q["id"] != "E52"]


def m_missing_findings(g: dict[str, Any]) -> None:
    _q(g, "E48")["expected_findings"] = []


# (name, mutator, needs_db)
CONTROLS: list[tuple[str, Any, bool]] = [
    ("fact_one_dong", m_fact_one_dong, True),
    ("evidence_one_dong", m_evidence_one_dong, True),
    ("calc_wrong", m_calc_wrong, False),
    ("must_contain_wrong", m_must_contain_wrong, True),
    ("seed_field_wrong", m_seed_field_wrong, False),
    ("seed_value_wrong", m_seed_value_wrong, False),
    ("t24_field_wrong", m_t24_field_wrong, False),
    ("wrong_page", m_wrong_page, True),
    ("unknown_doc_ref", m_unknown_doc_ref, False),
    ("knowledge_wrong_tool", m_knowledge_wrong_tool, False),
    ("group_count", m_group_count, False),
    ("missing_findings", m_missing_findings, False),
]


def db_reachable(settings: EvalSettings) -> bool:
    async def _probe() -> bool:
        import asyncpg

        conn = await asyncpg.connect(settings.asyncpg_dsn, timeout=5.0)
        await conn.close()
        return True

    try:
        return asyncio.run(_probe())
    except Exception:  # noqa: BLE001
        return False


def validate_file(path: Path, use_db: bool, settings: EvalSettings) -> ValidationResult:
    dataset, res = validate_golden_dataset(path, strict_full_set=True)
    if dataset is not None and use_db:
        asyncio.run(verify_evidence_against_db(dataset, settings, res, strict=True))
    return res


def run_controls(golden_path: Path = DEFAULT_GOLDEN, use_db: bool = True) -> list[dict[str, Any]]:
    settings = EvalSettings()
    use_db = use_db and db_reachable(settings)
    base = json.loads(golden_path.read_text(encoding="utf-8"))
    baseline = validate_file(golden_path, use_db, settings)
    results: list[dict[str, Any]] = [{"name": "BASELINE (golden gốc)", "caught": None, "errors": len(baseline.errors), "warnings": len(baseline.warnings), "skipped": False}]
    with tempfile.TemporaryDirectory() as tmp:
        for name, mutate, needs_db in CONTROLS:
            if needs_db and not use_db:
                results.append({"name": name, "caught": None, "errors": 0, "warnings": 0, "skipped": True})
                continue
            g = copy.deepcopy(base)
            mutate(g)
            p = Path(tmp) / f"{name}.json"
            p.write_text(json.dumps(g, ensure_ascii=False), encoding="utf-8")
            res = validate_file(p, use_db, settings)
            caught = len(res.errors) > len(baseline.errors) or len(res.warnings) > len(baseline.warnings)
            first = (res.errors or res.warnings or [""])[0]
            results.append({"name": name, "caught": caught, "errors": len(res.errors), "warnings": len(res.warnings), "skipped": False, "first": first[:200]})
    return results


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--golden", default=str(DEFAULT_GOLDEN))
    ap.add_argument("--no-db", action="store_true")
    args = ap.parse_args()
    results = run_controls(Path(args.golden), use_db=not args.no_db)
    ok = True
    for r in results:
        if r["caught"] is None and not r["skipped"]:
            print(f"[BASE] {r['name']}: errors={r['errors']} warnings={r['warnings']}")
            ok = ok and r["errors"] == 0 and r["warnings"] == 0
        elif r["skipped"]:
            print(f"[SKIP] {r['name']} (cần DB)")
        else:
            print(f"[{'CAUGHT' if r['caught'] else 'MISSED'}] {r['name']}: errors={r['errors']} warnings={r['warnings']} | {r.get('first', '')}")
            ok = ok and bool(r["caught"])
    caught = sum(1 for r in results[1:] if r["caught"])
    total = sum(1 for r in results[1:] if not r["skipped"])
    print(f"\nNegative control: {caught}/{total} lỗi được bắt")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
