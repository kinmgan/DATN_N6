"""Lệnh search trùng hệt lần trước không chạy lại và không ăn vào ngân sách tra cứu."""

from __future__ import annotations

import json
import uuid
from typing import Any

import pytest

from app.infrastructure.llm_gateway.types import ChatResult, ToolCall
from app.modules.investigation.agent.loop import DUPLICATE_SEARCH_MESSAGE, AgentLoop, _search_key
from app.modules.investigation.agent.state import AgentState
from tests.fakes.llm import FakeLLMGateway
from tests.unit.test_agent_loop_phase1 import _StubSearchDocumentsTool


class _CountingSearch(_StubSearchDocumentsTool):
    def __init__(self) -> None:
        super().__init__(uuid.uuid4(), uuid.uuid4())
        self.queries: list[str] = []

    async def run(self, **kwargs: Any):
        self.queries.append(str(kwargs.get("query")))
        return await super().run(**kwargs)


def test_search_key_ignores_top_k_case_and_spacing() -> None:
    a = _search_key("search_documents", {"query": "Doanh thu  thuần 2025", "top_k": 5})
    b = _search_key("search_documents", {"query": "doanh thu thuần 2025", "top_k": 10})
    assert a == b
    assert a != _search_key("search_documents", {"query": "doanh thu thuần 2025", "doc_id": str(uuid.uuid4())})
    assert a != _search_key("search_knowledge", {"query": "doanh thu thuần 2025"})
    assert _search_key("query_cic", {"tax_code": "1"}) is None


def test_calculate_key_depends_on_expression_and_variables_only() -> None:
    a = _search_key("calculate", {"expression": "a / b", "variables": {"a": 1, "b": 2}, "formula_name": "X"})
    assert a == _search_key("calculate", {"expression": "a/b", "variables": {"b": 2, "a": 1}, "formula_name": "Y"})
    assert a != _search_key("calculate", {"expression": "a/b", "variables": {"a": 1, "b": 3}})


def _call(cid: str, query: str) -> ToolCall:
    return ToolCall(id=cid, name="search_documents", arguments={"query": query})


@pytest.mark.asyncio
async def test_duplicate_search_is_skipped_and_free() -> None:
    final = {"final_answer": "Doanh thu thuần năm 2024 đạt 150 tỷ đồng.", "insufficient_evidence": False, "evidences": []}
    fake_llm = FakeLLMGateway(
        [
            ChatResult(content="", tool_calls=[_call("t1", "doanh thu 2024")], finish_reason="tool_calls"),
            # Cùng lượt: một lệnh trùng (khác hoa/thường) và một lệnh mới
            ChatResult(
                content="",
                tool_calls=[_call("t2", "Doanh thu 2024"), _call("t3", "doanh thu thuần 2024 thuyết minh")],
                finish_reason="tool_calls",
            ),
            FakeLLMGateway.answer(json.dumps(final, ensure_ascii=False)),
        ]
    )
    tool = _CountingSearch()
    state = AgentState.new(uuid.uuid4(), uuid.uuid4(), "Doanh thu 2024?", max_steps=6, timeout_s=60.0, max_tool_calls=7)

    _ = [ev async for ev in AgentLoop(fake_llm, tools=[tool]).run(state)]

    assert tool.queries == ["doanh thu 2024", "doanh thu thuần 2024 thuyết minh"]
    assert state.lookup_calls == 2
    dup_msgs = [m for m in state.messages if m.get("role") == "tool" and m.get("tool_call_id") == "t2"]
    assert dup_msgs and DUPLICATE_SEARCH_MESSAGE in dup_msgs[0]["content"]
