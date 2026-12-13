"""Câu trả lời kết luận bị cắt vì quá dài được viết lại với trần token lớn hơn."""

from __future__ import annotations

import uuid

from app.core.config import get_settings
from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.prompts import TRUNCATED_REPAIR_PREFIX
from app.modules.investigation.agent.state import AgentState
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from tests.fakes.llm import FakeLLMGateway

_FULL = '{"final_answer": "Doanh thu tăng.", "insufficient_evidence": false, "evidences": []}'
_CUT = '{"final_answer": "Doanh thu tăng.", "insufficient_evidence": false, "evidences": [{"extracted_content": "Bảng'


class _Tool(BaseTool):
    name = "search_documents"
    description = "tool giả"
    parameters = {"type": "object", "properties": {"query": {"type": "string"}}}

    async def run(self, **kwargs):
        return ToolResult(content={"results": []})


def _cut() -> object:
    res = FakeLLMGateway.answer(_CUT)
    res.finish_reason = "length"
    return res


async def _run(script) -> tuple[FakeLLMGateway, AgentState]:
    llm = FakeLLMGateway(script)
    state = AgentState.new(
        uuid.uuid4(), uuid.uuid4(), "q", max_steps=6, timeout_s=60,
        base_messages=[{"role": "user", "content": "q"}],
    )
    async for _ in AgentLoop(llm, tools=[_Tool()]).run(state):
        pass
    return llm, state


async def test_truncated_answer_is_rewritten_with_larger_budget():
    llm, state = await _run(
        [FakeLLMGateway.tool_call("search_documents", query="a"), _cut(), FakeLLMGateway.answer(_FULL)]
    )

    repair_call = llm.calls[-1]
    assert repair_call["messages"][-1]["content"].startswith(TRUNCATED_REPAIR_PREFIX)
    assert repair_call["params"]["max_tokens"] > get_settings().llm_max_tokens
    assert state.final_answer == "Doanh thu tăng."


async def test_truncated_answer_kept_when_rewrite_fails():
    _, state = await _run(
        [FakeLLMGateway.tool_call("search_documents", query="a"), _cut(), FakeLLMGateway.answer("")]
    )

    assert state.final_answer == "Doanh thu tăng."
