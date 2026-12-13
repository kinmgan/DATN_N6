"""Số không đối chiếu được với nguồn: cho model một lượt sửa, còn sót thì gắn cảnh báo tại dòng chứa số."""

from __future__ import annotations

import json
import uuid

from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.state import AgentState
from app.modules.investigation.agent.verifier import (
    UNVERIFIED_MARK,
    annotate_unsupported_numbers,
    format_vn_number,
)
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from tests.fakes.llm import FakeLLMGateway

_CHUNK_ID = str(uuid.uuid4())


def _answer(text: str) -> str:
    return json.dumps(
        {
            "final_answer": text,
            "insufficient_evidence": False,
            "evidences": [
                {
                    "extracted_content": "Tài sản ngắn hạn",
                    "reasoning_notes": "",
                    "confidence_score": 0.9,
                    "citations": [{"chunk_id": _CHUNK_ID, "quote_snippet": "Tài sản ngắn hạn 2.552 tỷ"}],
                }
            ],
        },
        ensure_ascii=False,
    )


class _Search(BaseTool):
    name = "search_documents"
    description = "tool giả"
    parameters = {"type": "object", "properties": {"query": {"type": "string"}}}

    async def run(self, **kwargs):
        src = {
            "chunk_id": _CHUNK_ID, "content_id": str(uuid.uuid4()), "doc_id": str(uuid.uuid4()),
            "doc_title": "BCTC 2025", "document_type": "BCTC", "source_scope": "workspace", "page_number": 3,
            "quote": "Tài sản ngắn hạn 2.552 tỷ đồng; nợ ngắn hạn 1.367 tỷ đồng",
        }
        return ToolResult(content={"results": [src]}, sources=[src])


async def _run(script):
    state = AgentState.new(
        uuid.uuid4(), uuid.uuid4(), "q", max_steps=6, timeout_s=60, max_tool_calls=12,
        base_messages=[{"role": "user", "content": "q"}],
    )
    llm = FakeLLMGateway(script)
    async for _ in AgentLoop(llm, tools=[_Search()]).run(state):
        pass
    return state, llm


def test_format_vn_number():
    assert format_vn_number(0.96) == "0,96"
    assert format_vn_number(2552.0) == "2.552"
    assert format_vn_number(1234.5) == "1.234,5"


def test_annotation_goes_inside_last_table_cell_and_after_text_lines():
    answer = "| Current Ratio | 0,96 lần [1] | KHÔNG ĐẠT |\nD/E là 1,52 [1]."
    items = [
        {"number": 0.96, "sentence": "| Current Ratio | 0,96 lần [1] | KHÔNG ĐẠT |"},
        {"number": 1.52, "sentence": "D/E là 1,52 [1]."},
    ]

    lines = annotate_unsupported_numbers(answer, items).split("\n")

    assert lines[0].endswith("chưa đối chiếu được với nguồn: 0,96* |")
    assert lines[1] == f"D/E là 1,52 [1]. {UNVERIFIED_MARK} *chưa đối chiếu được với nguồn: 1,52*"


async def test_unsupported_number_gets_one_fix_round():
    script = [
        FakeLLMGateway.tool_call("search_documents", query="tài sản ngắn hạn"),
        FakeLLMGateway.answer(_answer("Tài sản ngắn hạn là 9.999 tỷ đồng [1].")),
        FakeLLMGateway.answer(_answer("Tài sản ngắn hạn là 2.552 tỷ đồng [1].")),
    ]

    state, llm = await _run(script)

    assert "[SỐ LIỆU CHƯA ĐỐI CHIẾU ĐƯỢC]" in llm.calls[2]["messages"][-1]["content"]
    assert "9.999" in llm.calls[2]["messages"][-1]["content"]
    assert state.verify_retried
    assert state.final_answer == "Tài sản ngắn hạn là 2.552 tỷ đồng [1]."


async def test_still_unsupported_after_fix_round_is_annotated():
    bad = _answer("Tài sản ngắn hạn là 9.999 tỷ đồng [1].")
    script = [
        FakeLLMGateway.tool_call("search_documents", query="tài sản ngắn hạn"),
        FakeLLMGateway.answer(bad),
        FakeLLMGateway.answer(bad),
    ]

    state, llm = await _run(script)

    assert len(llm.calls) == 3
    assert state.final_answer.startswith("Tài sản ngắn hạn là 9.999 tỷ đồng [1].")
    assert "chưa đối chiếu được với nguồn: 9.999" in state.final_answer


async def test_empty_response_is_retried_without_spending_a_step():
    ok = _answer("Tài sản ngắn hạn là 2.552 tỷ đồng [1].")
    script = [
        FakeLLMGateway.tool_call("search_documents", query="tài sản ngắn hạn"),
        FakeLLMGateway.answer(""),
        FakeLLMGateway.answer(ok),
    ]

    state, llm = await _run(script)

    assert state.empty_responses == 1
    assert state.final_answer == "Tài sản ngắn hạn là 2.552 tỷ đồng [1]."
    assert state.step == 2


async def test_repeated_empty_responses_raise_llm_error():
    import pytest

    from app.modules.investigation.agent.loop import AgentLLMError

    script = [FakeLLMGateway.tool_call("search_documents", query="a")] + [FakeLLMGateway.answer("")] * 3
    with pytest.raises(AgentLLMError):
        await _run(script)


def test_numbers_from_cic_are_not_reported_as_unsupported():
    from app.modules.investigation.agent.parser import ParsedCitation, ParsedEvidence
    from app.modules.investigation.agent.state import ChunkMemoryItem
    from app.modules.investigation.agent.verifier import verify_final_answer

    cid = uuid.uuid4()
    chunk = ChunkMemoryItem(
        chunk_id=cid, content_id=uuid.uuid4(), doc_id=uuid.uuid4(), doc_title="BCTC", document_type="BCTC",
        source_scope="workspace", page_number=1, quote="Tài sản ngắn hạn 2.552 tỷ",
    )
    ev = ParsedEvidence(
        extracted_content="x", reasoning_notes="", confidence_score=0.9,
        citations=[ParsedCitation(quote_snippet="Tài sản", chunk_id=cid)],
    )
    report = verify_final_answer(
        "Điểm tín dụng 785 [1].", [ev], {str(cid): chunk}, [], external_numbers=[785.0]
    )

    assert report.unsupported_numbers == []
    assert [r["number"] for r in report.wrong_source_numbers] == [785.0]
