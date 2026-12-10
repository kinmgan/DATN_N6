"""AI-03 Tier 1: LLM đứt / treo giữa vòng lặp agent."""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

import pytest

from app.infrastructure.llm_gateway.types import ChatResult
from app.modules.investigation.agent.interrupted import (
    LLM_INTERRUPTED_NOTICE,
    build_interrupted_summary,
)
from app.modules.investigation.agent.loop import AgentLLMError, AgentLoop
from app.modules.investigation.agent.state import AgentState
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from tests.fakes.llm import FakeLLMGateway

_QUOTE = "Doanh thu thuần năm 2024 đạt 150 tỷ đồng."


class _SearchStub(BaseTool):
    name = "search_documents"
    description = "stub"
    parameters: dict[str, Any] = {"type": "object", "properties": {}}

    async def run(self, **kwargs: Any) -> ToolResult:
        return ToolResult(
            content={"ok": True},
            sources=[
                {"chunk_id": str(uuid.uuid4()), "doc_title": "BCTC 2024", "quote": _QUOTE}
            ],
        )


def _state() -> AgentState:
    return AgentState.new(uuid.uuid4(), uuid.uuid4(), "Doanh thu 2024?", max_steps=6, timeout_s=60)


async def _drain(loop: AgentLoop, state: AgentState) -> list[dict[str, Any]]:
    return [ev async for ev in loop.run(state)]


async def test_llm_error_mid_run_keeps_gathered_sources_for_summary():
    llm = FakeLLMGateway(
        [
            FakeLLMGateway.tool_call("search_documents"),
            FakeLLMGateway.stream_chunks([], error_after_chunk=RuntimeError("connection lost")),
        ]
    )
    state = _state()

    with pytest.raises(AgentLLMError):
        await _drain(AgentLoop(llm, tools=[_SearchStub()]), state)

    summary = build_interrupted_summary(state)
    assert LLM_INTERRUPTED_NOTICE in summary
    assert "BCTC 2024" in summary
    assert _QUOTE not in summary


async def test_hanging_llm_call_is_cut_at_step_timeout():
    class _HangingLLM(FakeLLMGateway):
        async def chat(self, messages, *, tools=None, **params) -> ChatResult:
            await asyncio.sleep(30)
            raise AssertionError("không bao giờ tới đây")

    state = _state()

    with pytest.raises(AgentLLMError) as exc_info:
        await _drain(AgentLoop(_HangingLLM(), tools=[_SearchStub()], llm_timeout_s=0.05), state)

    assert isinstance(exc_info.value.__cause__, TimeoutError)
    assert build_interrupted_summary(state) == LLM_INTERRUPTED_NOTICE


async def test_user_cancel_is_not_reported_as_llm_error():
    llm = FakeLLMGateway([FakeLLMGateway.stream_chunks([], cancel_after_chunk=0)])

    with pytest.raises(asyncio.CancelledError):
        await _drain(AgentLoop(llm, tools=[_SearchStub()]), _state())


async def test_failed_json_repair_keeps_the_answer_already_received():
    llm = FakeLLMGateway(
        [
            FakeLLMGateway.tool_call("search_documents"),
            FakeLLMGateway.answer("Doanh thu đạt 150 tỷ đồng."),
            FakeLLMGateway.stream_chunks([], error_after_chunk=RuntimeError("connection lost")),
        ]
    )
    state = _state()

    await _drain(AgentLoop(llm, tools=[_SearchStub()]), state)

    assert "150 tỷ" in state.final_answer
    assert state.termination is not None
