"""G4.1-G4.3, G4.6: scorer v2.0 mechanisms, each with a negative control."""

from __future__ import annotations

from evals.metrics_code import score_trace_code
from evals.schemas import (
    ExpectedFinding,
    GenerationUsageTrace,
    GoldenQuestion,
    GoldFact,
    NumericSpec,
    SSEEventRecord,
    ToolCallTrace,
    TraceRecord,
)
from evals.scoring_v2 import (
    extract_mentions,
    generation_cost_usd,
    latency_breakdown,
    match_numeric_fact,
    score_facts_v2,
    score_finding_key_numbers,
    sse_first_event_times,
)


def _spec(value, unit="VND", anchors=None, window=15):
    return NumericSpec(value=value, unit=unit, anchors=anchors or [], anchor_window_words=window)


def _m(spec, text):
    return match_numeric_fact(spec, text)[0]


# ---------------------------------------------------------------- G4.2 precision


def test_ty_two_decimals_tolerance_is_half_a_hundredth():
    spec = _spec(3631039418696)  # 3.631,039 tỷ -> shown 3.631,04
    assert _m(spec, "Doanh thu 3.631,04 tỷ đồng")
    assert not _m(spec, "Doanh thu 3.631,05 tỷ đồng")  # 0,011 tỷ off at 2 decimals
    assert not _m(spec, "Doanh thu 3.636,00 tỷ đồng")  # old 0.5% would have accepted (+0.13%)


def test_low_precision_ty_accepted_only_if_rounding_consistent():
    spec = _spec(3631039418696)
    assert _m(spec, "khoảng 3.631 tỷ đồng")
    assert not _m(spec, "khoảng 3.640 tỷ đồng")


def test_full_vnd_must_match_exactly():
    spec = _spec(1367856007665)
    assert _m(spec, "Tổng nợ phải trả là 1.367.856.007.665 đồng")
    assert not _m(spec, "Tổng nợ phải trả là 1.367.856.007.666 đồng")  # 1 đồng off
    # legacy 0.5% relative tolerance accepted this; v2 must not
    assert not _m(spec, "Tổng nợ phải trả là 1.370.000.000.000 đồng")


def test_percent_tolerance_one_hundredth_point():
    spec = _spec(62.865, "%")
    assert _m(spec, "tăng 62,86%")
    assert _m(spec, "tăng 62,87%")
    assert not _m(spec, "tăng 62,90%")
    assert not _m(spec, "tăng 63,50%")


def test_ratio_and_percent_equivalence():
    spec = _spec(1.8658, "ratio")
    assert _m(spec, "hệ số 1,87 lần")
    assert not _m(spec, "hệ số 1,90 lần")
    assert _m(_spec(10.83, "%"), "biên 10,83%")


def test_count_and_days_exact():
    assert _m(_spec(785, "count"), "điểm tín dụng 785")
    assert not _m(_spec(785, "count"), "điểm tín dụng 786")
    assert _m(_spec(90, "days"), "quá hạn trên 90 ngày")


def test_citation_markers_are_not_numbers():
    spec = _spec(41, "count", anchors=["trang"])
    assert not _m(spec, "Nợ phải trả lớn [BCTC hợp nhất 2025, Trang 41].")


# ---------------------------------------------------------------- G4.2 anchors


def test_anchor_wrong_entity_fails():
    """Negative control: right number, wrong entity -> must fail."""
    spec = _spec(1367856007665, anchors=["tổng nợ phải trả", "2025"])
    ok = "Tổng nợ phải trả năm 2025 là 1.367.856.007.665 đồng."
    wrong = (
        "Tổng tài sản của công ty là 1.367.856.007.665 đồng. Còn doanh thu thuần là một con số khác "
        "và không liên quan gì tới nghĩa vụ nợ nào cả trong báo cáo này."
    )
    assert _m(spec, ok)
    matched, unanchored = match_numeric_fact(spec, wrong)
    assert not matched and unanchored


def test_anchor_window_is_in_words():
    spec = _spec(5500000000, anchors=["nợ dài hạn"], window=5)
    near = "Nợ dài hạn 2024 là 5.500.000.000 đồng"
    far = "Nợ dài hạn " + "từ " * 12 + "5.500.000.000 đồng"
    assert _m(spec, near)
    assert not _m(spec, far)


def test_numeric_and_date_anchors_do_not_gate():
    # "1.632,71" and "2026" are not entity anchors; only "nhu cầu vốn lưu động" is.
    spec = _spec(1632707859078, anchors=["nhu cầu vốn lưu động", "1.632,71", "2026"])
    assert not _m(spec, "Vốn khác là 1.632,71 tỷ đồng " + "chữ " * 30 + "nhu cầu vốn lưu động")
    assert _m(spec, "Nhu cầu vốn lưu động của phương án là 1.632,71 tỷ đồng")


def test_same_value_facts_separated_by_anchor():
    """A04-style: two facts with the same value must not both pass from one number."""
    f1 = GoldFact(id="f1", text="a", numeric=_spec(100, "count", anchors=["tổng số cổ phần"]))
    f2 = GoldFact(id="f2", text="b", numeric=_spec(100, "count", anchors=["cổ phiếu quỹ"]))
    info = score_facts_v2([f1, f2], "Tổng số cổ phần là 100.")
    assert info["fact_matches"] == {"f1": True, "f2": False}


# ---------------------------------------------------------------- G4.2 weights


def test_required_weight_and_cap_below_half():
    req = GoldFact(id="r", text="r", numeric=_spec(1000, "count", anchors=["alpha"]), required=True)
    opt1 = GoldFact(id="o1", text="o", keywords_any=["beta"], required=False)
    opt2 = GoldFact(id="o2", text="o", keywords_any=["gamma"], required=False)
    # required missing, both optionals present: raw 2/4 = 0.5 -> capped to 0.49
    info = score_facts_v2([req, opt1, opt2], "beta gamma")
    assert info["fact_required_all"] is False
    assert info["fact_score"] <= 0.49
    # required present only: weight 2 of 4 -> 0.5 and required_all
    info2 = score_facts_v2([req, opt1, opt2], "alpha 1000")
    assert info2["fact_required_all"] is True
    assert info2["fact_score"] == 0.5
    # all present
    assert score_facts_v2([req, opt1, opt2], "alpha 1000 beta gamma")["fact_score"] == 1.0


def test_fact_requires_numeric_and_keyword():
    f = GoldFact(id="f", text="x", numeric=_spec(5500000000, anchors=["nợ dài hạn"]), keywords_any=["tất toán"])
    assert score_facts_v2([f], "Nợ dài hạn 5,5 tỷ đồng")["fact_matches"]["f"] is False
    assert score_facts_v2([f], "Nợ dài hạn 5,5 tỷ đồng đã tất toán")["fact_matches"]["f"] is True


def test_score_trace_code_uses_v2_and_legacy_flag():
    q = GoldenQuestion(
        id="T1",
        group="A",
        question="q",
        expected_intent="INVESTIGATE",
        gold_answer="a",
        gold_facts=[GoldFact(id="f1", text="t", numeric=_spec(1367856007665, anchors=["nợ phải trả"]))],
    )
    tr = TraceRecord(question_id="T1", group="A", run_idx=0, question="q", workspace_id="w",
                     final_answer="Nợ phải trả là 1.370.000.000.000 đồng")
    kw = dict(allowed_tax_code="1", allowed_cif_code="2")
    v2 = score_trace_code(q, tr, **kw)
    legacy = score_trace_code(q, tr, scorer_version="1.1", **kw)
    assert v2.num_facts_matched == 0 and v2.scorer_version == "2.0"
    assert legacy.num_facts_matched == 1  # old 0.5 % relative tolerance


# ---------------------------------------------------------------- scorer 2.1


def test_v21_keywords_ignore_dashes_v20_unchanged():
    f = GoldFact(id="f", text="x", keywords_all=["16/NQ-HĐQT"], keywords_any=["BIDV"])
    ans = "Nghị quyết 16/NQ HĐQT ngày 29/04/2025 tại BIDV"
    assert score_facts_v2([f], ans)["fact_matches"]["f"] is False  # 2.0 as reported before
    assert score_facts_v2([f], ans, extended=True)["fact_matches"]["f"] is True
    # negative control: another resolution number still fails
    assert score_facts_v2([f], "Nghị quyết 17/NQ HĐQT tại BIDV", extended=True)["fact_matches"]["f"] is False


def test_v21_anchor_ignores_dashes_and_keeps_number_offsets():
    spec = _spec(600000000000, anchors=["16/NQ-HĐQT"], window=5)
    ans = "Theo 16/NQ – HĐQT, hạn mức là 600.000.000.000 đồng"
    assert not match_numeric_fact(spec, ans)[0]
    assert match_numeric_fact(spec, ans, extended=True)[0]
    # a minus sign must not turn into a positive match
    assert not match_numeric_fact(spec, "Theo 16/NQ-HĐQT, chênh lệch -600.000.000.000 đồng", extended=True)[0]


def test_v21_alias_total_assets():
    f = GoldFact(id="f", text="x", numeric=_spec(3579098394545, anchors=["tổng tài sản"]))
    ans = "Tổng cộng tài sản: 3.579.098.394.545 VND"
    assert score_facts_v2([f], ans)["fact_matches"]["f"] is False
    assert score_facts_v2([f], ans, extended=True)["fact_matches"]["f"] is True


def test_v21_evidence_string_ignores_dashes():
    from evals.metrics_code import _texts_satisfy, normalize_for_match
    from evals.schemas import GoldEvidence

    ev = GoldEvidence(id="e", source="workspace", must_contain_all=["17/NQ-HĐQT"], must_contain_any=["VietinBank"])
    chunk = "Nghị quyết số 17/NQ HĐQT về hạn mức tại VietinBank"
    assert not _texts_satisfy(ev, normalize_for_match(chunk))
    assert _texts_satisfy(ev, normalize_for_match(chunk, fold=True), fold=True)


def test_score_trace_code_v21_and_unknown_version():
    import pytest

    q = GoldenQuestion(
        id="T2", group="A", question="q", expected_intent="INVESTIGATE", gold_answer="a",
        gold_facts=[GoldFact(id="f1", text="t", keywords_all=["41/NQ-HĐQT"])],
    )
    tr = TraceRecord(question_id="T2", group="A", run_idx=0, question="q", workspace_id="w",
                     final_answer="Nghị quyết 41/NQ HĐQT")
    kw = dict(allowed_tax_code="1", allowed_cif_code="2")
    assert score_trace_code(q, tr, scorer_version="2.0", **kw).fact_matches == {"f1": False}
    v21 = score_trace_code(q, tr, scorer_version="2.1", **kw)
    assert v21.fact_matches == {"f1": True} and v21.scorer_version == "2.1"
    assert v21.keyword_facts_matched_rate == 1.0
    with pytest.raises(ValueError):
        score_trace_code(q, tr, scorer_version="9.9", **kw)


# ---------------------------------------------------------------- G4.3 key numbers


def _finding():
    return ExpectedFinding(
        id="F1", severity="high", title="t", pass_criteria="p",
        key_numbers=[_spec(42699318278, anchors=["hạn mức tối đa"]), _spec(347300681722, anchors=["chênh lệch"])],
    )


def test_key_numbers_from_answer_or_calculate():
    ans = "Hạn mức tối đa theo công thức là 42,70 tỷ đồng."
    calc = ToolCallTrace(tool_name="calculate", arguments={}, output_text="347300681722.06134")
    got = score_finding_key_numbers([_finding()], ans, [calc])
    assert got["F1"] == {"found": 2, "total": 2, "via_calc": 1}


def test_key_numbers_missing_is_reported():
    """Negative control: neither answer nor calculate carries the number."""
    got = score_finding_key_numbers([_finding()], "Không đủ thông tin.", [])
    assert got["F1"]["found"] == 0


def test_key_numbers_ignore_failed_calculate():
    bad = ToolCallTrace(tool_name="calculate", arguments={}, output_text="42699318278", is_error=True)
    assert score_finding_key_numbers([_finding()], "", [bad])["F1"]["found"] == 0


# ---------------------------------------------------------------- G4.6


def _ev(seq, typ, ms, **payload):
    return SSEEventRecord(seq=seq, event_type=typ, received_ms=ms, payload={"type": typ, **payload})


def test_latency_breakdown_and_ttft():
    events = [
        _ev(0, "turn_started", 50),
        _ev(1, "status", 51),
        _ev(2, "intent_decided", 1400),
        _ev(3, "run_started", 1420),
        _ev(4, "step", 1430, step=0, phase="thinking_step_0"),
        _ev(5, "step", 14200, step=1, phase="tool_execution", tool="list_documents"),
        _ev(6, "step", 14220, step=1, phase="thinking_step_1"),
        _ev(7, "step", 27400, step=2, phase="tool_execution", tool="search_documents"),
        _ev(8, "step", 29400, step=2, phase="thinking_step_2"),
        _ev(9, "token", 40000),
        _ev(10, "final", 40100),
    ]
    lat = latency_breakdown(events, 40110)
    assert lat["gate_ms"] == 1350
    assert round(lat["llm_ms"]) == ((14200 - 1430) + (27400 - 14220) + (40000 - 29400))
    assert round(lat["tool_ms"]) == ((14220 - 14200) + (29400 - 27400))
    assert lat["final_ms"] == 100
    first, prog = sse_first_event_times(events)
    assert first == 50 and prog == 1420


def test_cost_uses_manifest_prices_and_never_guesses():
    gens = [GenerationUsageTrace(model="m/x", prompt_tokens=1_000_000, cached_tokens=400_000, completion_tokens=100_000)]
    pricing = {"models": {"m/x": {"prompt_per_mtok": 0.10, "completion_per_mtok": 0.30, "cached_prompt_per_mtok": 0.02}}}
    assert generation_cost_usd(gens, pricing) == round(0.6 * 0.10 + 0.4 * 0.02 + 0.1 * 0.30, 6)
    assert generation_cost_usd(gens, None) is None
    assert generation_cost_usd(gens, {"models": {"other": {"prompt_per_mtok": 1, "completion_per_mtok": 1}}}) is None


def test_extract_mentions_precision():
    m = extract_mentions("1.632,71 tỷ đồng và 62,865%")
    assert (m[0].decimals, m[0].unit) == (2, "ty")
    assert (m[1].decimals, m[1].unit) == (3, "pct")
