"""Chạy song song tool trong 1 bước + đối soát trích dẫn tất định (citation_reconcile)."""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any

import pytest

from app.core.enums import TerminationReason
from app.modules.investigation.agent.citation_reconcile import reconcile_citations
from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.parser import build_numbered_sources, parse_agent_final_output
from app.modules.investigation.agent.state import (
    AgentState,
    ChunkMemoryItem,
    ParsedCitation,
    ParsedEvidence,
)
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from tests.fakes.llm import FakeLLMGateway

# ---------------------------------------------------------------------------
# 1. Chạy song song tool
# ---------------------------------------------------------------------------


class _Probe:
    def __init__(self) -> None:
        self.active = 0
        self.max_active = 0


def _slow_tool(tool_name: str, probe: _Probe) -> BaseTool:
    class _Tool(BaseTool):
        name = tool_name
        description = "stub"
        parameters: dict[str, Any] = {"type": "object", "properties": {}}

        async def run(self, **kwargs: Any) -> ToolResult:
            probe.active += 1
            probe.max_active = max(probe.max_active, probe.active)
            await asyncio.sleep(0.05)
            probe.active -= 1
            return ToolResult(content={"tool": tool_name})

    return _Tool()


def _state(max_tool_calls: int, max_steps: int = 6) -> AgentState:
    return AgentState.new(
        uuid.uuid4(), uuid.uuid4(), "câu hỏi", max_steps=max_steps, timeout_s=60.0, max_tool_calls=max_tool_calls
    )


@pytest.mark.asyncio
async def test_tools_in_one_step_run_concurrently_and_keep_message_order():
    probe = _Probe()
    names = ["search_documents", "search_knowledge", "query_cic"]
    llm = FakeLLMGateway(
        [
            FakeLLMGateway.tool_calls([(n, {}) for n in names]),
            FakeLLMGateway.answer(json.dumps({"final_answer": "xong", "evidences": []})),
        ]
    )
    state = _state(max_tool_calls=12)

    _ = [ev async for ev in AgentLoop(llm, tools=[_slow_tool(n, probe) for n in names]).run(state)]

    assert probe.max_active == 3  # cả 3 tool chạy đồng thời
    assert state.tool_calls_count == 3
    assert state.step == 2  # 1 bước gọi tool + 1 bước kết luận
    assert state.termination == TerminationReason.GOAL_REACHED
    tool_msgs = [m for m in state.messages if m.get("role") == "tool"]
    assert [m["name"] for m in tool_msgs] == names  # đúng thứ tự tool_calls
    assert [m["tool_call_id"] for m in tool_msgs] == ["call_1", "call_2", "call_3"]


@pytest.mark.asyncio
async def test_parallel_batch_respects_tool_budget():
    probe = _Probe()
    names = ["search_documents", "search_knowledge", "query_cic"]
    llm = FakeLLMGateway(
        [
            FakeLLMGateway.tool_calls([(n, {}) for n in names]),
            FakeLLMGateway.answer(json.dumps({"final_answer": "xong", "evidences": []})),
        ]
    )
    state = _state(max_tool_calls=2)

    _ = [ev async for ev in AgentLoop(llm, tools=[_slow_tool(n, probe) for n in names]).run(state)]

    assert state.tool_calls_count == 2  # tool thứ 3 bị bỏ qua
    tool_msgs = [m for m in state.messages if m.get("role") == "tool"]
    assert len(tool_msgs) == 3
    assert "giới hạn số lần gọi công cụ" in tool_msgs[2]["content"]


# ---------------------------------------------------------------------------
# 2. Đối soát trích dẫn
# ---------------------------------------------------------------------------

_WS_QUOTE = "Hạn mức tín dụng ngắn hạn 390.000.000.000 đồng, doanh thu kế hoạch 3.667.560.000.000 đồng."
_KB_QUOTE = (
    "| POL-NED-003 | Doanh thu kế hoạch tăng > 30% so với thực hiện năm gần nhất → phải có hợp đồng "
    "đầu ra đã ký chứng minh tối thiểu 50% phần tăng thêm. | HARD |"
)
_SENTENCE = (
    "Doanh thu kế hoạch tăng trên 30% so với thực hiện năm gần nhất thì phải có hợp đồng đầu ra "
    "đã ký chứng minh tối thiểu 50% phần tăng thêm [1]."
)


def _chunk(quote: str, title: str, scope: str) -> ChunkMemoryItem:
    cid = uuid.uuid4()
    return ChunkMemoryItem(
        chunk_id=cid,
        content_id=uuid.uuid4(),
        doc_id=uuid.uuid4(),
        doc_title=title,
        document_type=None,
        source_scope=scope,
        page_number=1,
        quote=quote,
    )


def _evidence(chunk: ChunkMemoryItem) -> ParsedEvidence:
    return ParsedEvidence(
        extracted_content="x",
        reasoning_notes=None,
        confidence_score=0.9,
        citations=[ParsedCitation(chunk_id=chunk.chunk_id, quote_snippet=chunk.quote)],
    )


def test_reconcile_adds_missing_knowledge_source_without_shifting_numbers():
    ws = _chunk(_WS_QUOTE, "Giấy đề nghị vay", "workspace")
    kb = _chunk(_KB_QUOTE, "P01", "knowledge")
    memory = {str(ws.chunk_id): ws, str(kb.chunk_id): kb}

    answer, evidences, report = reconcile_citations(_SENTENCE, [_evidence(ws)], memory)

    assert report.added_sources == 1
    assert answer.endswith("[1] [2].")
    assert len(evidences) == 2
    assert evidences[1].citations[0].chunk_id == kb.chunk_id
    assert "50%" in evidences[1].citations[0].quote_snippet  # nguyên văn dòng chứa số
    assert build_numbered_sources(evidences)[2] == ("D", str(kb.chunk_id).lower())


def test_reconcile_reuses_existing_number_when_source_already_cited():
    ws = _chunk(_WS_QUOTE, "Giấy đề nghị vay", "workspace")
    kb = _chunk(_KB_QUOTE, "P01", "knowledge")
    memory = {str(ws.chunk_id): ws, str(kb.chunk_id): kb}

    answer, evidences, report = reconcile_citations(_SENTENCE, [_evidence(ws), _evidence(kb)], memory)

    assert report.added_sources == 0
    assert len(evidences) == 2
    assert answer.endswith("[1] [2].")


def test_reconcile_ignores_coincidental_number_with_low_text_overlap():
    ws = _chunk(_WS_QUOTE, "Giấy đề nghị vay", "workspace")
    other = _chunk("Cổ phiếu niêm yết rổ VN30 tối đa 50% theo giá đóng cửa bình quân.", "P02", "knowledge")
    memory = {str(ws.chunk_id): ws, str(other.chunk_id): other}
    sentence = "Hạn mức đề xuất 390 tỷ đồng, tương đương 50 tỷ mỗi quý [1]."

    answer, evidences, report = reconcile_citations(sentence, [_evidence(ws)], memory)

    assert report.added_sources == 0
    assert answer == sentence
    assert len(evidences) == 1


def test_parse_final_output_applies_reconciliation():
    ws = _chunk(_WS_QUOTE, "Giấy đề nghị vay", "workspace")
    kb = _chunk(_KB_QUOTE, "P01", "knowledge")
    memory = {str(ws.chunk_id): ws, str(kb.chunk_id): kb}
    raw = json.dumps(
        {
            "final_answer": _SENTENCE,
            "insufficient_evidence": False,
            "evidences": [
                {
                    "extracted_content": "Hạn mức 390 tỷ",
                    "citations": [{"chunk_id": str(ws.chunk_id), "quote_snippet": _WS_QUOTE}],
                }
            ],
        },
        ensure_ascii=False,
    )

    parsed = parse_agent_final_output(raw, memory)

    assert parsed.is_valid_json
    assert len(parsed.evidences) == 2
    assert "[1] [2]" in parsed.final_answer
