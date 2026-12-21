"""Tests cho golden v2.0.0 (G3): schema nhóm E, validate --strict, negative control, tính tái lập từ build_golden.py."""

from __future__ import annotations

import importlib.util
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest
from evals.config import EvalSettings
from evals.schemas import (
    CodeScoreRecord,
    ExpectedFinding,
    GoldenDataset,
    JudgeScoreRecord,
    NumericSpec,
    TraceRecord,
)
from evals.validate import (
    GoldFact,
    fact_number_traceable,
    safe_eval_decimal,
    validate_golden_dataset,
)

GOLDEN_DIR = Path(__file__).resolve().parent.parent / "golden"
GOLDEN_V2 = GOLDEN_DIR / "golden_set.json"
GOLDEN_V11 = GOLDEN_DIR / "golden_set.v1.1.0.json"
BUILD_DIR = GOLDEN_DIR / "build"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _import_build(name: str):
    sys.path.insert(0, str(BUILD_DIR))
    try:
        spec = importlib.util.spec_from_file_location(name, BUILD_DIR / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
        sys.modules[name] = mod
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        return mod
    finally:
        sys.path.remove(str(BUILD_DIR))


def _db_up() -> bool:
    nc = _import_build("negative_control")
    return nc.db_reachable(EvalSettings())


# ---------------------------------------------------------------------------
# validate --strict (không cần DB)
# ---------------------------------------------------------------------------


def test_v2_strict_validate_clean() -> None:
    ds, res = validate_golden_dataset(GOLDEN_V2, strict_full_set=True)
    assert res.ok, res.errors
    assert not res.warnings, res.warnings
    assert ds is not None and ds.dataset_version == "2.0.1"  # 2.0.1: sửa gold D47 (CHANGELOG)
    assert res.summary["group_counts"] == {"A": 13, "B": 12, "C": 14, "D": 8, "E": 5}
    assert res.summary["total_questions"] == 52


def test_v11_frozen_copy_still_loads_and_validates() -> None:
    ds, res = validate_golden_dataset(GOLDEN_V11, strict_full_set=True)
    assert res.ok, res.errors
    assert ds is not None and ds.legacy_single_tool and len(ds.questions) == 30


def test_v2_keeps_v11_question_ids() -> None:
    v11 = {q["id"] for q in _load(GOLDEN_V11)["questions"]}
    v2 = {q["id"] for q in _load(GOLDEN_V2)["questions"]}
    assert v11 <= v2
    assert v2 - v11 == {f"A{n}" for n in range(31, 36)} | {f"B{n}" for n in range(36, 41)} | {f"C{n}" for n in range(41, 45)} | {
        f"D{n}" for n in range(45, 48)
    } | {f"E{n}" for n in range(48, 53)}


def test_v2_findings_f1_to_f8_covered_and_e_group_shape() -> None:
    ds = GoldenDataset.model_validate(_load(GOLDEN_V2))
    ids = {fd.id for q in ds.questions for fd in q.expected_findings}
    assert ids == {f"F{i}" for i in range(1, 9)}
    for q in ds.questions:
        if q.group != "E":
            continue
        assert q.expected_findings and q.synthetic
        assert {"search_documents", "search_knowledge"} <= set(q.expected_tools)
    traps = {fd.id: fd.expected_behavior for q in ds.questions for fd in q.expected_findings}
    assert traps["F6"] == traps["F7"] == "explain_not_flag" and traps["F1"] == "flag"


def test_v2_numeric_facts_have_anchors_and_calc_match_decimal() -> None:
    ds = GoldenDataset.model_validate(_load(GOLDEN_V2))
    for q in ds.questions:
        for f in q.gold_facts:
            if f.numeric is not None:
                assert f.numeric.anchors, f"{q.id}.{f.id}"
        for c in q.calc:
            actual = safe_eval_decimal(c.expression)
            exp = Decimal(str(c.expected))
            tol = Decimal("0.5") if actual == actual.to_integral_value() else abs(actual) * Decimal("1e-9")
            assert abs(actual - exp) <= tol, f"{q.id}: {c.expression}"


def test_v2_synthetic_flags_are_consistent() -> None:
    raw = _load(GOLDEN_V2)
    docs = raw["workspace_ref"]["documents"]
    assert {k for k, d in docs.items() if d.get("synthetic")} == {"phuong_an_vay", "kb_P01", "kb_P02"}
    for q in raw["questions"]:
        if any(e.get("synthetic") for e in q["gold_evidence"]):
            assert q.get("synthetic"), q["id"]
    # fact dựa trên ngưỡng P01 phải đánh dấu synthetic
    by_id = {q["id"]: q for q in raw["questions"]}
    assert next(f for f in by_id["C19"]["gold_facts"] if f["id"] == "f4").get("synthetic")
    assert next(f for f in by_id["C21"]["gold_facts"] if f["id"] == "f5").get("synthetic")


def test_v2_routing_and_tool_expectations() -> None:
    ds = GoldenDataset.model_validate(_load(GOLDEN_V2))
    q = {x.id: x for x in ds.questions}
    for qid in ("B14", "B15", "B36", "B37", "B38", "B39"):
        assert q[qid].expected_tools == ["search_knowledge"], qid
    for qid in ("A32", "B40"):
        assert q[qid].expected_tools == ["search_documents"] and q[qid].routing_trap, qid
    assert q["B38"].routing_trap and q["B38"].expected_tools == ["search_knowledge"]
    assert q["D29"].optional_tools == []
    assert q["B09"].expected_tools == ["list_documents"]
    assert "search_knowledge" in q["D26"].forbidden_tools
    # bẫy: A08 neo Báo cáo thường niên, A34 neo ĐHĐCĐ 2026 (hai kế hoạch 2026 khác nhau)
    assert "Báo cáo thường niên 2025" in q["A08"].question and "ĐHĐCĐ" in q["A34"].question or "Đại hội đồng cổ đông" in q["A34"].question


def test_v2_documents_cover_13_workspace_and_15_kb_with_real_content_ids() -> None:
    ds = GoldenDataset.model_validate(_load(GOLDEN_V2))
    docs = ds.workspace_ref.documents
    assert sum(1 for d in docs.values() if d.scope == "workspace") == 13
    assert sum(1 for d in docs.values() if d.scope == "knowledge") == 15
    assert all(d.resolved_content_id for d in docs.values())
    assert len(ds.workspace_ref.content_ids) == 13


def test_group_e_accepted_by_trace_and_score_schemas() -> None:
    TraceRecord(question_id="E48", group="E", run_idx=0, question="q", workspace_id="w")
    CodeScoreRecord(question_id="E48", group="E", run_idx=0)
    JudgeScoreRecord(question_id="E48", group="E", run_idx=0)
    fd = ExpectedFinding(id="F1", severity="high", title="t", pass_criteria="c", key_numbers=[NumericSpec(value=1.0, unit="ratio", anchors=["x"])])
    assert fd.expected_behavior == "flag"


# ---------------------------------------------------------------------------
# Truy nguồn số & tái lập
# ---------------------------------------------------------------------------


def _fact(value: float, unit: str) -> GoldFact:
    return GoldFact(id="f", text="t", numeric=NumericSpec(value=value, unit=unit, anchors=["a"]))  # type: ignore[arg-type]


def test_fact_number_traceable_rules() -> None:
    text = "doanh thu thuan 3631039418696 dong 3631,04 ty 62,30% va 3.800 ty"
    norm = "doanh thu thuan 3631039418696 dong 363104 ty 6230% va 3800 ty"
    assert fact_number_traceable(_fact(3631039418696, "VND"), norm, [], [])
    assert not fact_number_traceable(_fact(3631039418697, "VND"), norm, [], [])  # sửa 1 đồng
    assert fact_number_traceable(_fact(3_800_000_000_000, "VND"), norm, [], [])  # số tròn tỷ
    assert fact_number_traceable(_fact(62.3, "%"), norm, [], [])
    assert fact_number_traceable(_fact(62.3, "%"), "", [0.623013], [])  # từ calc
    assert not fact_number_traceable(_fact(62.9, "%"), norm, [0.623013], [])
    assert text  # giữ biến để dễ đọc


def test_golden_reproducible_from_build_script_no_db() -> None:
    """golden_set.json phải bằng đúng đầu ra của build_golden.py (không sửa tay)."""
    bg = _import_build("build_golden")
    rebuilt = bg.build(no_db=True)
    assert json.loads(json.dumps(rebuilt, ensure_ascii=False)) == _load(GOLDEN_V2)


# ---------------------------------------------------------------------------
# Negative control
# ---------------------------------------------------------------------------


def test_negative_controls_offline_all_caught() -> None:
    nc = _import_build("negative_control")
    results = nc.run_controls(GOLDEN_V2, use_db=False)
    assert results[0]["errors"] == 0 and results[0]["warnings"] == 0
    for r in results[1:]:
        if r["skipped"]:
            continue
        assert r["caught"], f"không bắt được lỗi: {r['name']}"


@pytest.mark.skipif(not _db_up(), reason="DB workspace DHC không khả dụng")
def test_negative_controls_with_db_all_caught() -> None:
    nc = _import_build("negative_control")
    results = nc.run_controls(GOLDEN_V2, use_db=True)
    assert results[0]["errors"] == 0 and results[0]["warnings"] == 0
    assert all(r["caught"] for r in results[1:]), [r["name"] for r in results[1:] if not r["caught"]]
    assert not any(r["skipped"] for r in results[1:])
