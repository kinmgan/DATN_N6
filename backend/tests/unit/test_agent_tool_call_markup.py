"""Lệnh gọi tool viết thành chữ (định dạng gốc của Gemma) không được lọt ra làm câu trả lời (eval D28)."""

from __future__ import annotations

import json
import uuid

import pytest

from app.infrastructure.llm_gateway.types import ChatResult, ToolCall
from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.parser import (
    contains_tool_call_markup,
    parse_agent_final_output,
    strip_tool_call_markup,
)
from app.modules.investigation.agent.prompts import TOOL_CALL_MARKUP_RETRY_PROMPT
from app.modules.investigation.agent.state import AgentState
from tests.fakes.llm import FakeLLMGateway
from tests.unit.test_agent_loop_phase1 import _StubListDocumentsTool

GEMMA_RAW = "<|tool_call>call:search_documents{top_k:10}<tool_call|>"


@pytest.mark.parametrize(
    "text",
    [
        GEMMA_RAW,
        '<tool_call>{"name": "search_documents", "arguments": {"query": "R&D"}}</tool_call>',
        "call:calculate{expression:1+1}",
        "Cần tra thêm.\n<|tool_call>call:search_documents{query:doanh thu EU",
    ],
)
def test_detects_tool_call_markup(text: str) -> None:
    assert contains_tool_call_markup(text)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Doanh thu thuần năm 2025 đạt 3.631,04 tỷ đồng.",
        '{"final_answer": "Hồ sơ gọi đây là call: option", "evidences": []}',
        "Theo recall: không có thông tin.",
    ],
)
def test_ignores_normal_answers(text: str) -> None:
    assert not contains_tool_call_markup(text)


def test_parser_never_returns_raw_tool_call_syntax() -> None:
    assert strip_tool_call_markup(GEMMA_RAW) == ""
    only_markup = parse_agent_final_output(GEMMA_RAW, {})
    assert "tool_call" not in only_markup.final_answer
    assert only_markup.final_answer  # thông báo lỗi định dạng, không rỗng

    mixed = parse_agent_final_output("Hồ sơ không có số liệu R&D theo thị trường.\n" + GEMMA_RAW, {})
    assert mixed.final_answer == "Hồ sơ không có số liệu R&D theo thị trường."


@pytest.mark.asyncio
async def test_loop_reprompts_once_then_uses_real_answer() -> None:
    answer = {
        "final_answer": "Hồ sơ không có số liệu chi phí R&D tại Bắc Mỹ hay doanh thu xuất khẩu sang EU.",
        "insufficient_evidence": True,
        "evidences": [],
    }
    fake_llm = FakeLLMGateway(
        [
            ChatResult(
                content="",
                tool_calls=[ToolCall(id="tc_1", name="list_documents", arguments={"scope": "workspace"})],
                finish_reason="tool_calls",
            ),
            FakeLLMGateway.answer(GEMMA_RAW),
            FakeLLMGateway.answer(json.dumps(answer, ensure_ascii=False)),
        ]
    )
    state = AgentState.new(
        uuid.uuid4(), uuid.uuid4(), "DHC chi bao nhiêu cho R&D ở Bắc Mỹ?", max_steps=6, timeout_s=60.0, max_tool_calls=7
    )

    _ = [ev async for ev in AgentLoop(fake_llm, tools=[_StubListDocumentsTool(uuid.uuid4())]).run(state)]

    assert state.markup_retried
    assert state.final_answer == answer["final_answer"]
    assert any(m.get("content") == TOOL_CALL_MARKUP_RETRY_PROMPT for m in state.messages)


@pytest.mark.asyncio
async def test_loop_never_shows_markup_when_model_repeats_it() -> None:
    fake_llm = FakeLLMGateway(
        [
            ChatResult(
                content="",
                tool_calls=[ToolCall(id="tc_1", name="list_documents", arguments={"scope": "workspace"})],
                finish_reason="tool_calls",
            ),
            FakeLLMGateway.answer(GEMMA_RAW),
            FakeLLMGateway.answer(GEMMA_RAW),
            FakeLLMGateway.answer(GEMMA_RAW),
        ]
    )
    state = AgentState.new(
        uuid.uuid4(), uuid.uuid4(), "DHC chi bao nhiêu cho R&D ở Bắc Mỹ?", max_steps=6, timeout_s=60.0, max_tool_calls=7
    )

    _ = [ev async for ev in AgentLoop(fake_llm, tools=[_StubListDocumentsTool(uuid.uuid4())]).run(state)]

    assert state.final_answer
    assert "tool_call" not in state.final_answer
