"""Câu trả lời trích dẫn chunk_id không tồn tại: bắt tra cứu lại một lần, rồi không hiển thị số liệu bịa."""

from __future__ import annotations

import json
import uuid

from app.core.enums import TerminationReason
from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.prompts import UNGROUNDED_ANSWER_NOTICE, UNGROUNDED_RETRY_PROMPT
from app.modules.investigation.agent.state import AgentState
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from tests.fakes.llm import FakeLLMGateway

_CHUNK_ID = str(uuid.uuid4())


def _answer(text: str, chunk_id: str) -> str:
    return json.dumps(
        {
            "final_answer": text,
            "insufficient_evidence": False,
            "evidences": [
                {
                    "extracted_content": "Current Ratio 1,87",
                    "reasoning_notes": "",
                    "confidence_score": 0.9,
                    "citations": [{"chunk_id": chunk_id, "quote_snippet": "Tài sản ngắn hạn 2.552"}],
                }
            ],
        },
        ensure_ascii=False,
    )


_FAKE = _answer("Current Ratio là 2,15 [1], vượt ngưỡng 1,5 [2].", str(uuid.uuid4()))


class _Search(BaseTool):
    name = "search_documents"
    description = "tool giả"
    parameters = {"type": "object", "properties": {"query": {"type": "string"}}}

    async def run(self, **kwargs):
        doc_id = str(uuid.uuid4())
        src = {
            "chunk_id": _CHUNK_ID, "content_id": str(uuid.uuid4()), "doc_id": doc_id, "doc_title": "BCTC 2025",
            "document_type": "BCTC", "source_scope": "workspace", "page_number": 3,
            "quote": "Tài sản ngắn hạn 2.552 tỷ, nợ ngắn hạn 1.367 tỷ",
        }
        return ToolResult(content={"results": [src]}, sources=[src])


async def _run(script, *, max_steps: int = 6):
    state = AgentState.new(
        uuid.uuid4(), uuid.uuid4(), "q", max_steps=max_steps, timeout_s=60, max_tool_calls=12,
        base_messages=[{"role": "user", "content": "q"}],
    )
    async for _ in AgentLoop(FakeLLMGateway(script), tools=[_Search()]).run(state):
        pass
    return state


async def test_fabricated_citations_trigger_one_lookup_retry():
    script = [
        FakeLLMGateway.answer(_FAKE),
        FakeLLMGateway.tool_call("search_documents", query="tài sản ngắn hạn"),
        FakeLLMGateway.answer(_answer("Tài sản ngắn hạn là 2.552 tỷ [1].", _CHUNK_ID)),
    ]

    state = await _run(script)

    assert any(m.get("content") == UNGROUNDED_RETRY_PROMPT for m in state.messages)
    assert state.final_answer == "Tài sản ngắn hạn là 2.552 tỷ [1]."
    assert len(state.parsed_evidences) == 1
    assert state.termination == TerminationReason.GOAL_REACHED


async def test_still_fabricated_after_retry_shows_notice():
    state = await _run([FakeLLMGateway.answer(_FAKE), FakeLLMGateway.answer(_FAKE)])

    assert state.final_answer == UNGROUNDED_ANSWER_NOTICE
    assert state.termination == TerminationReason.INSUFFICIENT_EVIDENCE
    assert "2,15" not in state.final_answer


async def test_answer_without_citation_marks_is_left_alone():
    plain = json.dumps({"final_answer": "Xin chào", "insufficient_evidence": False, "evidences": []})

    state = await _run([FakeLLMGateway.answer(plain)])

    assert state.final_answer == "Xin chào"
    assert not state.grounding_retried
