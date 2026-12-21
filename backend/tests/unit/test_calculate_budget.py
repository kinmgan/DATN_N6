"""`calculate` không ăn vào ngân sách tool tra cứu nhưng vẫn có trần riêng."""

from __future__ import annotations

import json
import uuid

from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.state import AgentState
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from tests.fakes.llm import FakeLLMGateway

_FINAL = '{"final_answer": "Xong", "insufficient_evidence": false, "evidences": []}'


class _Search(BaseTool):
    name = "search_documents"
    description = "tool giả"
    parameters = {"type": "object", "properties": {"query": {"type": "string"}}}

    async def run(self, **kwargs):
        return ToolResult(content={"results": []})


class _Calc(BaseTool):
    name = "calculate"
    description = "tool giả"
    parameters = {"type": "object", "properties": {"expression": {"type": "string"}}}

    def __init__(self):
        self.runs = 0

    async def run(self, **kwargs):
        self.runs += 1
        return ToolResult(content={"result": 1})


async def _run(script, *, max_tool_calls: int, max_calculate_calls: int = 30):
    calc = _Calc()
    state = AgentState.new(
        uuid.uuid4(), uuid.uuid4(), "q", max_steps=6, timeout_s=60,
        max_tool_calls=max_tool_calls, base_messages=[{"role": "user", "content": "q"}],
    )
    state.max_calculate_calls = max_calculate_calls
    async for _ in AgentLoop(FakeLLMGateway(script), tools=[_Search(), calc]).run(state):
        pass
    return state, calc


async def test_calculate_runs_after_lookup_budget_is_spent():
    script = [
        FakeLLMGateway.tool_calls([("search_documents", {"query": "a"}), ("search_documents", {"query": "b"})]),
        FakeLLMGateway.tool_calls([("calculate", {"expression": f"1+{i}"}) for i in range(5)]),
        FakeLLMGateway.answer(_FINAL),
    ]

    state, calc = await _run(script, max_tool_calls=3)

    assert calc.runs == 5
    assert state.lookup_calls == 2
    assert state.final_answer == "Xong"


async def test_calculate_has_its_own_cap():
    script = [FakeLLMGateway.tool_calls([("calculate", {"expression": f"1+{i}"}) for i in range(4)]), FakeLLMGateway.answer(_FINAL)]

    state, calc = await _run(script, max_tool_calls=12, max_calculate_calls=3)

    assert calc.runs == 3
    skipped = [json.loads(m["content"]) for m in state.messages if m["role"] == "tool" and "error" in m["content"]]
    assert len(skipped) == 1 and "(3)" in skipped[0]["error"]


async def test_lookup_budget_still_stops_the_run():
    script = [
        FakeLLMGateway.tool_calls([("search_documents", {"query": "a"}), ("search_documents", {"query": "b"})]),
        FakeLLMGateway.answer(_FINAL),
    ]

    state, _ = await _run(script, max_tool_calls=2)

    assert state.check_limits() is not None
