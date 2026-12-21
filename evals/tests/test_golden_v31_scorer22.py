"""Golden v3.1 (sửa đáp án qua overrides) và scorer 2.2 (chỉ đọc kết quả `calculate`)."""

from __future__ import annotations

import json
from pathlib import Path

from evals.golden.build.build_natural import apply_overrides, build, question_table
from evals.metrics_code import _calc_result_values
from evals.schemas import GoldenDataset, GoldFact
from evals.scoring_v2 import score_facts_v2

GOLDEN = Path(__file__).resolve().parents[1] / "golden"


def _load(name):
    return json.loads((GOLDEN / name).read_text(encoding="utf-8"))


def test_v31_file_matches_its_sources():
    expected = apply_overrides(
        build(_load("golden_set.json"), question_table(_load("golden_set.natural.v3.1.0.qa.json"))),
        _load("build/answer_overrides.v3.1.0.json"),
    )
    assert _load("golden_set.natural.v3.1.0.json") == expected
    GoldenDataset.model_validate(expected)


def test_either_plan_is_accepted_only_with_its_source():
    ds = GoldenDataset.model_validate(_load("golden_set.natural.v3.1.0.json"))
    facts = next(q for q in ds.questions if q.id == "A34").gold_facts
    plan = (
        "{src}: kế hoạch 2026 tổng doanh thu {a} tỷ đồng, công ty mẹ {b} tỷ đồng, Bao Bì Bến Tre {c} tỷ đồng, "
        "lợi nhuận sau thuế {d} tỷ đồng."
    )
    agm = plan.format(src="Theo tài liệu ĐHĐCĐ", a="3.660", b="3.235", c="425", d="300")
    report = plan.format(src="Theo Báo cáo thường niên", a="3.800", b="3.362", c="438", d="350")
    assert score_facts_v2(facts, agm, extended=True)["fact_score"] == 1.0
    assert score_facts_v2(facts, report, extended=True)["fact_score"] == 1.0
    assert score_facts_v2(facts, report.replace("Báo cáo thường niên", "hồ sơ"), extended=True)["fact_score"] < 0.5


def test_fact_without_alternatives_is_unchanged():
    fact = GoldFact(id="f1", text="x", numeric={"value": 390e9})
    assert score_facts_v2([fact], "Hạn mức 390 tỷ đồng")["fact_score"] == 1.0
    assert score_facts_v2([fact], "Hạn mức 380 tỷ đồng")["fact_score"] == 0.0


def test_calc_reads_only_the_result():
    out = json.dumps({"expression": "100000000000 + 150000000000", "result": 250000000000, "raw_result": 250000000000.0})
    assert set(_calc_result_values(out)) == {250000000000.0}
    assert _calc_result_values('{"expression": "1 + 2", "result": 3, "unit"') == [3.0]
