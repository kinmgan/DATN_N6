"""Cấu hình `agent_thinking_steps`: chỉ bật suy luận ở N bước đầu của agent."""

from __future__ import annotations

import uuid

import pytest

from app.core.config import get_settings
from app.modules.investigation.agent.loop import THINKING_STEP_MAX_TOKENS, AgentLoop
from app.modules.investigation.agent.state import AgentState
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from tests.fakes.llm import FakeLLMGateway

_FINAL = '{"final_answer": "Xong", "insufficient_evidence": false, "evidences": []}'


class _EchoTool(BaseTool):
    name = "search_documents"
    description = "tool giả"
    parameters = {"type": "object", "properties": {"query": {"type": "string"}}}

    async def run(self, **kwargs):
        return ToolResult(content={"query": kwargs.get("query")})


@pytest.mark.parametrize("thinking_steps", [0, 2])
async def test_thinking_only_enabled_for_first_steps(monkeypatch, thinking_steps):
    monkeypatch.setattr(get_settings(), "agent_thinking_steps", thinking_steps)
    llm = FakeLLMGateway([*(FakeLLMGateway.tool_call("search_documents", query=q) for q in "abc"), FakeLLMGateway.answer(_FINAL)])
    state = AgentState.new(uuid.uuid4(), uuid.uuid4(), "q", max_steps=6, timeout_s=60)
    async for _ in AgentLoop(llm, tools=[_EchoTool()]).run(state):
        pass

    assert len(llm.calls) == 4
    for step, call in enumerate(llm.calls):
        if step < thinking_steps:
            assert call["params"]["enable_thinking"] is True
            assert call["params"]["max_tokens"] >= THINKING_STEP_MAX_TOKENS
        else:
            assert "enable_thinking" not in call["params"]
