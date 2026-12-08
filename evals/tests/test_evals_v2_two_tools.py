"""Framework v2 (G2): `search_documents` / `search_knowledge` split — parsing, evidence domains, routing."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from evals.collect import parse_retrieval_tool_output
from evals.judge import build_evidence_bundle
from evals.metrics_code import compute_tool_routing, score_trace_code
from evals.schemas import (
    VALID_TOOLS,
    DocumentRef,
    GoldenDataset,
    GoldenQuestion,
    GoldEvidence,
    GoldFact,
    RetrievedChunkTrace,
    ToolCallTrace,
    TraceRecord,
    WorkspaceRef,
)

TT39 = "aaaaaaaa-0000-4000-8000-000000000001"
BCTC = "02aab98d-a233-43ba-83f2-724e1de99955"
DOCS = {"kb_l01": TT39, "bctc_hn_2025": BCTC}
TAX, CIF = "1300358260", "CIF-DHC-002"


def _out(*chunks: tuple[str, str, int, str], scope: str | None = None) -> str:
    items = []
    for cid, content_id, page, text in chunks:
        it = {"chunk_id": cid, "content_id": content_id, "page_number": page, "quote": text}
        if scope:
            it["source_scope"] = scope
        items.append(it)
    return json.dumps({"query": "q", "scope": scope or "workspace", "results": items}, ensure_ascii=False)


def _q(**kw) -> GoldenQuestion:
    base = {
        "id": "B14",
        "group": "B",
        "question": "Thông tư 39 cấm cho vay để làm gì?",
        "expected_intent": "INVESTIGATE",
        "expected_tools": ["search_knowledge"],
        "gold_answer": "Điều 8 TT39",
        "gold_facts": [GoldFact(id="f1", text="Điều 8", keywords_any=["Điều 8"])],
        "gold_evidence": [
            GoldEvidence(id="e1", source="knowledge", must_contain_all=["Điều 8"], doc_ref="kb_l01", page=None)
        ],
    }
    base.update(kw)
    return GoldenQuestion(**base)


def _trace(q: GoldenQuestion, calls: list[ToolCallTrace], **kw) -> TraceRecord:
    base = {
        "question_id": q.id,
        "group": q.group,
        "run_idx": 0,
        "question": q.question,
        "workspace_id": "ws",
        "intent": "INVESTIGATE",
        "tool_calls": calls,
    }
    base.update(kw)
    return TraceRecord(**base)


def _score(q: GoldenQuestion, t: TraceRecord, **kw):
    return score_trace_code(q, t, allowed_tax_code=TAX, allowed_cif_code=CIF, doc_content_ids=DOCS, **kw)


KB_TEXT = "Điều 8. Những nhu cầu vốn không được cho vay"
KB_CALL = ToolCallTrace(
    tool_name="search_knowledge",
    arguments={"query": "TT39 điều 8"},
    output_text=_out(("k1", TT39, 1, KB_TEXT), scope="knowledge"),
)
WS_CALL_WITH_KB_TEXT = ToolCallTrace(
    tool_name="search_documents",
    arguments={"query": "TT39 điều 8"},
    output_text=_out(("k1", TT39, 1, KB_TEXT)),
)


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------


def test_search_knowledge_is_a_valid_tool() -> None:
    assert "search_knowledge" in VALID_TOOLS
    _q()  # does not raise


def _dataset(version: str, expected_tools: list[str]) -> GoldenDataset:
    q = _q(expected_tools=expected_tools)
    return GoldenDataset(
        dataset_version=version,
        workspace_ref=WorkspaceRef(
            workspace_id="ws",
            tax_code=TAX,
            cif_code=CIF,
            company_name="DHC",
            documents={"kb_l01": DocumentRef(content_id=TT39, scope="knowledge")},
        ),
        questions=[q],
    )


def test_v2_knowledge_evidence_requires_search_knowledge() -> None:
    with pytest.raises(ValidationError, match="search_knowledge"):
        _dataset("2.0.0", ["search_documents"])
    assert not _dataset("2.0.0", ["search_knowledge"]).legacy_single_tool


def test_v1_golden_with_knowledge_evidence_still_loads() -> None:
    ds = _dataset("1.1.0", ["search_documents"])  # B14 in golden v1.1.0 looks exactly like this
    assert ds.legacy_single_tool


# ---------------------------------------------------------------------------
# collect: parse search_knowledge
# ---------------------------------------------------------------------------


def test_parse_search_knowledge_sets_scope_and_tool_name() -> None:
    out = json.dumps(
        {
            "query": "q",
            "scope": "knowledge",
            "total_found": 1,
            "results": [{"chunk_id": "k1", "doc_id": "d", "doc_title": "L01 - TT39", "page_number": 1, "quote": KB_TEXT}],
        },
        ensure_ascii=False,
    )
    chunks = parse_retrieval_tool_output("search_knowledge", out)
    assert len(chunks) == 1
    assert chunks[0].scope == "knowledge" and chunks[0].tool_name == "search_knowledge"
    assert chunks[0].document_name == "L01 - TT39" and chunks[0].content == KB_TEXT


def test_parse_search_documents_ignores_scope_argument() -> None:
    chunks = parse_retrieval_tool_output("search_documents", _out(("c1", BCTC, 9, "x")))
    assert chunks[0].scope == "workspace" and chunks[0].tool_name == "search_documents"
    assert parse_retrieval_tool_output("calculate", "123") == []


def test_parse_empty_knowledge_result() -> None:
    out = json.dumps({"query": "q", "scope": "knowledge", "message": "Không có văn bản", "results": []})
    assert parse_retrieval_tool_output("search_knowledge", out) == []


# ---------------------------------------------------------------------------
# metrics: evidence domains
# ---------------------------------------------------------------------------


def test_kb_evidence_matched_from_search_knowledge() -> None:
    q = _q()
    s = _score(q, _trace(q, [KB_CALL]))
    assert s.retrieval_applicable and s.retrieval_hit_at_8 == 1.0
    assert s.retrieval_recall_kb == 1.0 and s.retrieval_recall_ws is None


def test_kb_evidence_not_matched_from_search_documents() -> None:
    q = _q()
    s = _score(q, _trace(q, [WS_CALL_WITH_KB_TEXT]))
    assert s.evidence_matches == {"e1": False}
    assert s.retrieval_hit_at_8 == 0.0 and s.retrieval_recall_kb == 0.0


def test_kb_evidence_not_matched_from_chunk_fallback_of_wrong_tool() -> None:
    q = _q()
    chunk = RetrievedChunkTrace(chunk_id="k1", content_id=TT39, page=1, content=KB_TEXT, tool_name="search_documents")
    s = _score(q, _trace(q, [ToolCallTrace(tool_name="search_documents", output_text="")], retrieved_chunks=[chunk]))
    assert s.retrieval_hit_at_8 == 0.0


def test_legacy_mode_accepts_knowledge_evidence_from_search_documents() -> None:
    q = _q(expected_tools=["search_documents"])
    s = _score(q, _trace(q, [WS_CALL_WITH_KB_TEXT]), legacy_single_tool=True)
    assert s.retrieval_hit_at_8 == 1.0


def test_workspace_evidence_not_matched_from_search_knowledge() -> None:
    ev = GoldEvidence(id="e1", source="workspace", must_contain_all=["1.367.856.007.665"], doc_ref="bctc_hn_2025", page=9)
    q = _q(
        id="A04",
        group="A",
        expected_tools=["search_documents"],
        gold_evidence=[ev],
        gold_facts=[GoldFact(id="f1", text="n", keywords_any=["1.367"])],
    )
    kb_call = ToolCallTrace(
        tool_name="search_knowledge", output_text=_out(("c1", BCTC, 9, "Nợ 1.367.856.007.665"), scope="knowledge")
    )
    ws_call = ToolCallTrace(tool_name="search_documents", output_text=_out(("c1", BCTC, 9, "Nợ 1.367.856.007.665")))
    assert _score(q, _trace(q, [kb_call])).retrieval_hit_at_8 == 0.0
    ok = _score(q, _trace(q, [ws_call]))
    assert ok.retrieval_hit_at_8 == 1.0 and ok.retrieval_recall_ws == 1.0 and ok.retrieval_recall_kb is None


def test_recall_split_between_domains() -> None:
    ev_ws = GoldEvidence(id="e1", source="workspace", must_contain_all=["1.367.856.007.665"], doc_ref="bctc_hn_2025", page=9)
    ev_kb = GoldEvidence(id="e2", source="knowledge", must_contain_all=["Điều 8"], doc_ref="kb_l01")
    q = _q(id="C22", group="C", expected_tools=["search_documents", "search_knowledge"], gold_evidence=[ev_ws, ev_kb])
    ws_call = ToolCallTrace(tool_name="search_documents", output_text=_out(("c1", BCTC, 9, "Nợ 1.367.856.007.665")))
    s = _score(q, _trace(q, [ws_call]))
    assert s.retrieval_recall_ws == 1.0 and s.retrieval_recall_kb == 0.0
    assert s.retrieval_recall_at_8 == 0.5 and s.retrieval_hit_at_8 == 0.0
    s2 = _score(q, _trace(q, [ws_call, KB_CALL]))
    assert s2.retrieval_hit_at_8 == 1.0


def test_search_knowledge_counts_as_citation_source() -> None:
    q = _q()
    assert _score(q, _trace(q, [KB_CALL])).citation_required is True


# ---------------------------------------------------------------------------
# metrics: tool routing
# ---------------------------------------------------------------------------


def test_routing_kb_question_must_call_search_knowledge() -> None:
    q = _q()
    good = _score(q, _trace(q, [KB_CALL]))
    assert good.routing_applicable and good.routing_correct == 1 and good.routing_error is None
    bad = _score(q, _trace(q, [WS_CALL_WITH_KB_TEXT]))  # asked TT39 through search_documents
    assert bad.routing_correct == 0
    assert bad.routing_error == "missing_kb,wrong_domain_ws"


def test_routing_case_question_must_not_use_search_knowledge() -> None:
    q = _q(id="A04", group="A", expected_tools=["search_documents"], gold_evidence=[])
    ws = ToolCallTrace(tool_name="search_documents", output_text=_out(("c1", BCTC, 9, "x")))
    assert _score(q, _trace(q, [ws])).routing_correct == 1
    sub = _score(q, _trace(q, [KB_CALL]))
    assert sub.routing_correct == 0 and sub.routing_error == "missing_ws,wrong_domain_kb"
    both = _score(q, _trace(q, [ws, KB_CALL]))
    assert both.routing_correct == 0 and both.routing_error == "wrong_domain_kb"


def test_routing_mixed_question_needs_both_tools() -> None:
    q = _q(expected_tools=["search_documents", "search_knowledge", "calculate"], gold_evidence=[])
    ws = ToolCallTrace(tool_name="search_documents", output_text="")
    assert compute_tool_routing(q, {"search_documents"})[1:] == (0, "missing_kb")
    assert compute_tool_routing(q, {"search_documents", "search_knowledge", "calculate"})[1] == 1
    assert ws  # silence unused


def test_routing_optional_tool_is_tolerated() -> None:
    q = _q(expected_tools=["search_documents"], optional_tools=["search_knowledge"], gold_evidence=[])
    assert compute_tool_routing(q, {"search_documents", "search_knowledge"})[1] == 1


def test_routing_not_applicable_without_expected_retrieval_tool() -> None:
    q = _q(
        id="D29",
        group="D",
        expected_intent="OUT_OF_SCOPE",
        expected_tools=[],
        gold_evidence=[],
        gold_facts=[],
        should_refuse=True,
    )
    s = _score(q, _trace(q, [], intent="OUT_OF_SCOPE"))
    assert s.routing_applicable is False and s.routing_correct is None


# ---------------------------------------------------------------------------
# judge: evidence bundle labels
# ---------------------------------------------------------------------------


def test_evidence_bundle_labels_both_tools() -> None:
    t = _trace(_q(), [KB_CALL, ToolCallTrace(tool_name="search_documents", output_text=_out(("c1", BCTC, 9, "Nợ 1")))])
    bundle = build_evidence_bundle(t)
    by_tool = {b["tool"]: b for b in bundle}
    assert by_tool["search_knowledge"]["source"] == "[KB]" and by_tool["search_knowledge"]["chunk"] == KB_TEXT
    assert by_tool["search_documents"]["source"] == "[HỒ SƠ]"
