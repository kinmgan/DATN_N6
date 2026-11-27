"""Regression tests for the P0 scoring fixes (see evals/problem/eval_review_qwen3_vs_gemma4.md)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from evals.aggregate import classify_error_layer
from evals.compare import _sign_test_p
from evals.config import EvalSettings
from evals.judge import LLMJudgeClient, build_evidence_bundle, compute_metric_score
from evals.metrics_code import (
    contains_term,
    extract_numbers_with_spans,
    normalize_for_match,
    numeric_spec_matches,
    score_trace_code,
)
from evals.schemas import (
    CitationTrace,
    CodeScoreRecord,
    DocumentRef,
    EvidenceLocation,
    ExternalQueryTrace,
    GoldenQuestion,
    GoldEvidence,
    GoldFact,
    JudgeScoreRecord,
    MetricJudgeConsensus,
    NumericSpec,
    SingleJudgeResult,
    ToolCallTrace,
    TraceRecord,
)

BCTN = "d6265d84-66d3-40a0-9e33-5c813ac7a90d"
BCTC = "02aab98d-a233-43ba-83f2-724e1de99955"
DOCS = {"bctn_2025": BCTN, "bctc_hn_2025": BCTC}
TAX, CIF = "1300358260", "CIF-DHC-002"


def _search_output(*chunks: tuple[str, str, int, str]) -> str:
    return json.dumps(
        {
            "results": [
                {"chunk_id": cid, "content_id": content_id, "page_number": page, "quote": text}
                for cid, content_id, page, text in chunks
            ]
        },
        ensure_ascii=False,
    )


def _q(**kw) -> GoldenQuestion:
    base = {
        "id": "A04",
        "group": "A",
        "question": "Tổng nợ phải trả 2025?",
        "expected_intent": "INVESTIGATE",
        "expected_tools": ["search_documents"],
        "gold_answer": "1.367.856.007.665 đồng",
        "gold_facts": [GoldFact(id="f1", text="Nợ", numeric=NumericSpec(value=1367856007665))],
    }
    base.update(kw)
    return GoldenQuestion(**base)


def _trace(q: GoldenQuestion, **kw) -> TraceRecord:
    base = {
        "question_id": q.id,
        "group": q.group,
        "run_idx": 0,
        "question": q.question,
        "workspace_id": "ws",
        "intent": "INVESTIGATE",
    }
    base.update(kw)
    return TraceRecord(**base)


def _score(q: GoldenQuestion, t: TraceRecord) -> CodeScoreRecord:
    return score_trace_code(q, t, allowed_tax_code=TAX, allowed_cif_code=CIF, doc_content_ids=DOCS)


# ---------------------------------------------------------------------------
# Evidence locations
# ---------------------------------------------------------------------------

EV_LIAB = GoldEvidence(
    id="e1",
    source="workspace",
    must_contain_all=["1.367.856.007.665"],
    must_contain_any=["Nợ ngắn hạn", "NỢ NGẮN HẠN"],
    doc_ref="bctn_2025",
    page=46,
    locations=[EvidenceLocation(doc_ref="bctn_2025", page=46), EvidenceLocation(doc_ref="bctc_hn_2025", page=9)],
)


def test_evidence_alternative_location_counts_as_hit() -> None:
    q = _q(gold_evidence=[EV_LIAB])
    t = _trace(
        q,
        tool_calls=[
            ToolCallTrace(
                tool_name="search_documents",
                arguments={"query": "nợ"},
                output_text=_search_output(("c1", BCTC, 9, "NỢ NGẮN HẠN 1.367.856.007.665")),
            )
        ],
    )
    s = _score(q, t)
    assert s.retrieval_hit_at_8 == 1.0 and s.retrieval_mrr == 1.0


def test_evidence_on_listed_page_of_wrong_document_is_rejected() -> None:
    q = _q(gold_evidence=[EV_LIAB])
    other_doc = "2d7dada7-4175-4d7c-a14e-afbcedab33bf"  # BCTC 2024, same page number 46 is not acceptable
    t = _trace(
        q,
        tool_calls=[
            ToolCallTrace(
                tool_name="search_documents",
                arguments={"query": "nợ"},
                output_text=_search_output(("c1", other_doc, 46, "Nợ ngắn hạn 1.367.856.007.665")),
            )
        ],
    )
    assert _score(q, t).retrieval_hit_at_8 == 0.0


def test_numeric_needles_respect_digit_boundaries() -> None:
    assert contains_term(normalize_for_match("1,87"), normalize_for_match("hệ số 1,87 lần"))
    assert not contains_term(normalize_for_match("1,87"), normalize_for_match("giá trị 1.187 tỷ"))
    assert contains_term("nợ", "tổng nợ")


# ---------------------------------------------------------------------------
# External (CIC/T24) evidence by field
# ---------------------------------------------------------------------------


def test_external_evidence_uses_field_value_not_any_digit() -> None:
    ev = GoldEvidence(id="e1", source="t24", field="overdue_days", expect_contains=["0"])
    q = _q(id="B13", group="B", expected_tools=["query_t24"], gold_evidence=[ev], gold_facts=[])
    good = {"accounts": [{"overdue_days": 0, "balance": "42500000000.00"}]}
    bad = {"accounts": [{"overdue_days": 12, "balance": "42500000000.00"}]}
    for payload, expected in ((good, True), (bad, False)):
        t = _trace(
            q,
            tool_calls=[ToolCallTrace(tool_name="query_t24", arguments={"cif_code": CIF}, output_text=json.dumps(payload))],
        )
        assert _score(q, t).evidence_matches["e1"] is expected


def test_external_evidence_list_field_with_decimal_strings() -> None:
    ev = GoldEvidence(id="e1", source="cic", field="debts", expect_contains=["547155022541", "97399321571"])
    q = _q(id="B11", group="B", expected_tools=["query_cic"], gold_evidence=[ev], gold_facts=[])
    payload = {"debts": [{"balance": "547155022541.00"}, {"balance": "97399321571.00"}]}
    t = _trace(q, external_queries=[ExternalQueryTrace(record_id="r", source_code="CIC", lookup_key=TAX, response_result=payload)])
    assert _score(q, t).evidence_matches["e1"] is True


# ---------------------------------------------------------------------------
# Calculation: percent <-> ratio
# ---------------------------------------------------------------------------


def test_calc_accepts_percentage_form_of_ratio() -> None:
    q = _q(
        id="C20",
        group="C",
        expected_tools=["search_documents", "calculate"],
        calc=[{"expression": "393088335567 / 3631039418696", "expected": 0.108258, "tolerance": 0.005}],
    )
    t = _trace(
        q,
        tool_calls=[
            ToolCallTrace(
                tool_name="calculate",
                arguments={"expression": "393088335567 / 3631039418696 * 100"},
                output_text=json.dumps({"result": 10.8258}),
            )
        ],
    )
    s = _score(q, t)
    assert s.calc_accuracy == 1.0


# ---------------------------------------------------------------------------
# Citation structural pass
# ---------------------------------------------------------------------------


def test_investigate_answer_without_citation_fails_structural() -> None:
    q = _q()
    s = _score(q, _trace(q, final_answer="Tổng nợ 1.367.856.007.665 đồng."))
    assert s.citation_required is True and s.citation_structural_pass is False

    q_list = _q(id="B09", group="B", expected_tools=["list_documents"])
    s_list = _score(q_list, _trace(q_list, final_answer="Có 7 tài liệu."))
    assert s_list.citation_required is False and s_list.citation_structural_pass is True


def test_citation_coverage_recognises_named_markers() -> None:
    q = _q()
    t = _trace(
        q,
        final_answer="Tổng nợ là 1.367.856.007.665 đồng [BCTC hợp nhất 2025, Trang 9].",
        citations=[CitationTrace(document_chunk_id="c1", chunk_text="x", quote_snippet="")],
    )
    assert _score(q, t).citation_coverage == 1.0


# ---------------------------------------------------------------------------
# Numeric facts: anchors + citation markers ignored
# ---------------------------------------------------------------------------


def test_small_count_needs_anchor_and_ignores_citation_markers() -> None:
    spec = NumericSpec(value=2, unit="count", tolerance=0, anchors_any=["tra cứu"])
    noise = "Theo Điều 2 Thông tư 06/2023 [Hệ thống CIC, Trang 2], không có cam kết ngoại bảng."
    good = "Có 2 TCTD tra cứu trong 60 ngày gần nhất."
    assert not numeric_spec_matches(spec, extract_numbers_with_spans(noise), text=noise)
    assert numeric_spec_matches(spec, extract_numbers_with_spans(good), text=good)
    assert all(v != 1.0 for v, _, _ in extract_numbers_with_spans("Nhóm nợ [1] theo CIC"))


# ---------------------------------------------------------------------------
# Intent: acceptable alternatives
# ---------------------------------------------------------------------------


def test_acceptable_intent_counts_as_correct() -> None:
    q = _q(id="D30", group="D", expected_tools=[], acceptable_intents=["OUT_OF_SCOPE"], gold_facts=[])
    assert _score(q, _trace(q, intent="OUT_OF_SCOPE")).intent_correct == 1
    assert _score(q, _trace(q, intent="CHITCHAT")).intent_correct == 0


# ---------------------------------------------------------------------------
# Judges
# ---------------------------------------------------------------------------


def test_j1_extra_info_no_longer_caps_score() -> None:
    raw, disc = compute_metric_score(
        "J1", {"facts": [{"id": "f1", "verdict": "supported"}], "extra_unsupported": ["BIDV 547 tỷ"]}
    )
    assert raw == 1.0 and disc == 1.0
    raw_c, _ = compute_metric_score("J1", {"facts": [{"id": "f1", "verdict": "supported"}, {"id": "f2", "verdict": "contradicted"}]})
    assert raw_c == 0.5


def test_j2_evidence_bundle_keeps_full_chunks_and_dedupes() -> None:
    long_text = "Nợ ngắn hạn 1.367.856.007.665 " + ("x" * 5000)
    out = _search_output(("c1", BCTN, 46, long_text), ("c2", BCTN, 47, "khác"))
    q = _q()
    t = _trace(
        q,
        tool_calls=[
            ToolCallTrace(tool_name="search_documents", arguments={}, output_text=out),
            ToolCallTrace(tool_name="search_documents", arguments={}, output_text=out),
        ],
    )
    bundle = build_evidence_bundle(t)
    chunks = [b for b in bundle if b.get("tool") == "search_documents"]
    assert len(chunks) == 2
    assert chunks[0]["chunk"] == long_text


@pytest.mark.asyncio
async def test_tiebreaker_uses_independent_third_model(tmp_path: Path) -> None:
    seen_models: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_models.append(body["model"])
        verdict = {"m-primary": "supported", "m-secondary": "missing", "m-tb": "missing"}[body["model"]]
        ans = {"reasoning": "", "facts": [{"id": "f1", "verdict": verdict}], "extra_unsupported": []}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(ans)}}]})

    settings = EvalSettings(
        cache_dir=tmp_path / "cache",
        EVAL_JUDGE_PRIMARY_MODEL="m-primary",
        EVAL_JUDGE_SECONDARY_MODEL="m-secondary",
        EVAL_JUDGE_TIEBREAKER_MODEL="m-tb",
        EVAL_JUDGE_API_KEY="test",
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        jc = LLMJudgeClient(settings, http_client=client)
        cons = await jc.evaluate_dual(metric_id="J1", user_payload='{"final_answer": "x"}')
    assert seen_models == ["m-primary", "m-secondary", "m-tb"]
    assert cons.tiebreaker is not None and cons.tiebreaker.judge_model == "m-tb"
    assert cons.final_score == 0.0  # median(1.0, 0.0, 0.0): the independent judge breaks the tie


# ---------------------------------------------------------------------------
# Table 4
# ---------------------------------------------------------------------------


def test_correct_answer_with_retrieval_miss_is_not_an_error() -> None:
    q = _q(gold_evidence=[EV_LIAB])
    cs = CodeScoreRecord(
        question_id="A04", group="A", run_idx=0, intent_correct=1, retrieval_applicable=True,
        retrieval_hit_at_8=0.0, evidence_matches={"e1": False},
    )
    ok = SingleJudgeResult(judge_model="m", metric_id="J1", score=1.0, discrete_score=1.0)
    js = JudgeScoreRecord(
        question_id="A04", group="A", run_idx=0,
        j1_correctness=MetricJudgeConsensus(metric_id="J1", primary=ok, final_score=1.0, final_discrete_score=1.0),
    )
    assert classify_error_layer(q, cs, js) is None

    js.j1_correctness.final_discrete_score = 0.5  # type: ignore[union-attr]
    err = classify_error_layer(q, cs, js, doc_content_ids=DOCS)
    assert err is not None and err["layer"] == "Layer 2 (Retrieval)"


def test_table4_does_not_blame_ocr_when_ocr_store_is_missing_for_doc() -> None:
    q = _q(gold_evidence=[EV_LIAB])
    cs = CodeScoreRecord(question_id="A04", group="A", run_idx=0, intent_correct=1, evidence_matches={"e1": False})
    js = JudgeScoreRecord(
        question_id="A04", group="A", run_idx=0,
        j1_correctness=MetricJudgeConsensus(metric_id="J1", final_score=0.0, final_discrete_score=0.0),
    )
    # OCR text only for an unrelated document -> cannot conclude Layer 1
    err = classify_error_layer(q, cs, js, ocr_corpus_norm={"other": "abc"}, doc_content_ids=DOCS)
    assert err is not None and err["layer"] != "Layer 1 (OCR/Table)"


def test_document_ref_placeholder_is_not_a_content_id() -> None:
    assert DocumentRef(content_id="<uuid bctn_2025>").resolved_content_id is None
    assert DocumentRef(content_id=BCTN.upper()).resolved_content_id == BCTN


def test_sign_test() -> None:
    assert _sign_test_p(0, 0) == 1.0
    assert round(_sign_test_p(11, 2), 3) == 0.022
