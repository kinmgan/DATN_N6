"""Chặn số model tự nhẩm: khớp số theo chữ số viết ra, kiểm cả câu không trích dẫn, tính lại khi bị ép kết luận."""

from __future__ import annotations

import json
import uuid

from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.parser import ParsedCitation, ParsedEvidence
from app.modules.investigation.agent.quote_utils import extract_numbers_with_tolerance, number_in
from app.modules.investigation.agent.state import AgentState, ChunkMemoryItem
from app.modules.investigation.agent.verifier import verify_final_answer
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.investigation.tools.calculate import CalculateTool, normalize_vn_numbers
from tests.fakes.llm import FakeLLMGateway

_CID = str(uuid.uuid4())
_QUOTE = "Nhu cầu vốn 1.632,71 tỷ; vốn tự có 770,85 tỷ; vay nơi khác 819,16 tỷ; chi phí khác 133 tỷ"


def _verify(text, **kw):
    cid = uuid.UUID(_CID)
    chunk = ChunkMemoryItem(
        chunk_id=cid, content_id=cid, doc_id=cid, doc_title="PA", document_type="PA",
        source_scope="workspace", page_number=1, quote=_QUOTE,
    )
    ev = ParsedEvidence("x", "", 0.9, [ParsedCitation(quote_snippet="x", chunk_id=cid)])
    return [r["number"] for r in verify_final_answer(text, [ev], {_CID: chunk}, [], **kw).unsupported_numbers]


def test_tolerance_follows_written_digits():
    assert extract_numbers_with_tolerance("132,66 và 1.632 và 62%") == [(132.66, 0.01), (1632.0, 1.0), (62.0, 1.0)]
    assert number_in(1632.71, [1632707859077.9], abs_tol=0.01)
    assert not number_in(132.66, [133.0], abs_tol=0.01)


def test_invented_number_near_a_source_number_is_flagged():
    assert _verify("Hạn mức tối đa 132,66 tỷ [1].") == [132.66]
    assert _verify("Nhu cầu vốn 1.632,7 tỷ [1].") == []


def test_uncited_sentence_is_checked_only_against_known_numbers():
    assert _verify("Biên lợi nhuận là 108,3%.") == []
    assert _verify("Biên lợi nhuận là 108,3%.", known_numbers=[393.0, 3631.0]) == [108.3]
    assert _verify("Doanh nghiệp xin vay 390 tỷ.", known_numbers=[390e9]) == []


async def test_calculate_accepts_vietnamese_grouped_numbers():
    res = await CalculateTool().run(
        formula_name="D/A", expression="(1.367.856.007.665 / 3.579.098.394.545) * 100", variables={}
    )
    assert not res.is_error and res.content["result"] == 38.2179
    assert normalize_vn_numbers("1.234.567,89 + 1.5") == "1234567.89 + 1.5"
    assert normalize_vn_numbers("1.234 * 2") == "1.234 * 2"


class _Search(BaseTool):
    name = "search_documents"
    description = "tool giả"
    parameters = {"type": "object", "properties": {"query": {"type": "string"}}}

    async def run(self, **kwargs):
        src = {
            "chunk_id": _CID, "content_id": _CID, "doc_id": _CID, "doc_title": "PA", "document_type": "PA",
            "source_scope": "workspace", "page_number": 1, "quote": _QUOTE,
        }
        return ToolResult(content={"results": [src]}, sources=[src])


def _answer(text):
    return json.dumps(
        {"final_answer": text, "insufficient_evidence": False, "evidences": [{
            "extracted_content": "x", "reasoning_notes": "", "confidence_score": 0.9,
            "citations": [{"chunk_id": _CID, "quote_snippet": "Nhu cầu vốn 1.632,71 tỷ"}]}]},
        ensure_ascii=False,
    )


async def test_forced_conclusion_can_still_recalculate():
    state = AgentState.new(
        uuid.uuid4(), uuid.uuid4(), "q", max_steps=1, timeout_s=60, max_tool_calls=12,
        base_messages=[{"role": "user", "content": "q"}],
    )
    llm = FakeLLMGateway([
        FakeLLMGateway.tool_call("search_documents", query="nhu cầu vốn"),
        FakeLLMGateway.answer(_answer("Hạn mức tối đa 132,66 tỷ [1].")),
        FakeLLMGateway.tool_call(
            "calculate", formula_name="Hạn mức", expression="1632.71 - 770.85 - 819.16", variables={}
        ),
        FakeLLMGateway.answer(_answer("Hạn mức tối đa 42,70 tỷ [1].")),
    ])
    async for _ in AgentLoop(llm, tools=[_Search(), CalculateTool()]).run(state):
        pass

    assert [t["function"]["name"] for t in llm.calls[2]["tools"]] == ["calculate"]
    assert state.final_answer == "Hạn mức tối đa 42,70 tỷ [1]."
    assert state.calculate_calls == 1


async def test_repeated_calculation_returns_known_result_without_running_again():
    state = AgentState.new(
        uuid.uuid4(), uuid.uuid4(), "q", max_steps=6, timeout_s=60, max_tool_calls=12,
        base_messages=[{"role": "user", "content": "q"}],
    )
    call = {"expression": "1632.71 - 770.85", "variables": {}, "unit": "tỷ"}
    llm = FakeLLMGateway([
        FakeLLMGateway.tool_call("search_documents", query="nhu cầu vốn"),
        FakeLLMGateway.tool_call("calculate", formula_name="Còn lại", **call),
        FakeLLMGateway.tool_call("calculate", formula_name="Tên khác", **call),
        FakeLLMGateway.answer(_answer("Còn lại 861,86 tỷ [1].")),
    ])
    async for _ in AgentLoop(llm, tools=[_Search(), CalculateTool()]).run(state):
        pass

    assert state.calculate_calls == 1
    assert "861.86 tỷ" in llm.calls[3]["messages"][-1]["content"]
    assert state.final_answer == "Còn lại 861,86 tỷ [1]."
