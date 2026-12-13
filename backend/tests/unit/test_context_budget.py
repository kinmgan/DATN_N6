"""Gọn kết quả tool, khử chunk trùng và trần context trong agent loop."""

from __future__ import annotations

import copy
import json
import uuid

import pytest

from app.core.config import get_settings
from app.core.enums import TerminationReason
from app.modules.investigation.agent.context_budget import (
    DUPLICATE_NOTE,
    NO_NEW_RESULTS_MESSAGE,
    build_llm_view,
    estimate_context_tokens,
    fit_search_view,
)
from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.state import AgentState
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from tests.fakes.llm import FakeLLMGateway

_FINAL = '{"final_answer": "Xong", "insufficient_evidence": false, "evidences": []}'


def _item(n: int, *, text_chars: int = 40) -> dict:
    return {
        "chunk_id": str(uuid.UUID(int=n)),
        "content_id": str(uuid.UUID(int=100 + n)),
        "doc_id": str(uuid.UUID(int=200)),
        "doc_title": "BCTC 2025",
        "document_type": "báo cáo tài chính",
        "source_scope": "workspace",
        "page_number": n,
        "quote": "x" * text_chars,
        "distance": 0.2,
    }


class _SearchTool(BaseTool):
    name = "search_documents"
    description = "tool giả"
    parameters = {"type": "object", "properties": {"query": {"type": "string"}}}

    def __init__(self, items: list[dict]):
        self.items = items

    async def run(self, **kwargs):
        return ToolResult(content={"query": kwargs.get("query"), "results": self.items}, sources=self.items)


async def _run_loop(script, items) -> tuple[FakeLLMGateway, AgentState]:
    llm = FakeLLMGateway(script)
    # Prompt hệ thống ngắn để các ngưỡng trong test không phụ thuộc độ dài SYSTEM_PROMPT
    state = AgentState.new(
        uuid.uuid4(),
        uuid.uuid4(),
        "Doanh thu?",
        max_steps=6,
        timeout_s=60,
        base_messages=[{"role": "user", "content": "Doanh thu?"}],
    )
    async for _ in AgentLoop(llm, tools=[_SearchTool(items)]).run(state):
        pass
    return llm, state


def _tool_payloads(state: AgentState) -> list[dict]:
    payloads = []
    for message in state.messages:
        if message["role"] == "tool":
            text = message["content"]
            payloads.append(json.loads(text[text.index("{") : text.rindex("}") + 1]))
    return payloads


@pytest.fixture
def window(monkeypatch):
    """Đặt context window nhỏ: `window(soft, reserve)` -> trần mềm = soft, trần cứng = soft + reserve."""

    def _set(soft_tokens: int, reserve: int = 0) -> None:
        settings = get_settings()
        monkeypatch.setattr(settings, "llm_max_tokens", 100)
        monkeypatch.setattr(settings, "agent_context_reserve_tokens", reserve)
        monkeypatch.setattr(settings, "llm_context_window", soft_tokens + reserve + 100)

    return _set


def test_search_view_drops_internal_fields_without_mutating_source():
    content = {"query": "q", "results": [_item(1)]}
    original = copy.deepcopy(content)

    view = build_llm_view("search_documents", content, set())

    assert set(view["results"][0]) == {"chunk_id", "doc_id", "doc_title", "page_number", "quote"}
    assert content == original


def test_search_view_replaces_seen_chunks_with_stub():
    content = {"results": [_item(1), _item(2)]}

    partly = build_llm_view("search_knowledge", content, {_item(1)["chunk_id"]})
    assert partly["results"][0] == {"chunk_id": _item(1)["chunk_id"], "note": DUPLICATE_NOTE}
    assert partly["results"][1]["quote"]
    assert "message" not in partly

    everything = build_llm_view("search_knowledge", content, {i["chunk_id"] for i in content["results"]})
    assert everything["message"] == NO_NEW_RESULTS_MESSAGE


def test_list_documents_view_drops_content_id():
    summary = {"workspace_documents_count": 1, "workspace_counts_by_type": {"Báo cáo tài chính": 1}}
    content = {
        "summary": summary,
        "workspace_documents": [{"doc_id": "d", "content_id": "c", "status": "INDEXED"}],
    }

    view = build_llm_view("list_documents", content, set())

    assert view == {
        "summary": summary,
        "workspace_documents": [{"doc_id": "d", "status": "INDEXED"}],
    }


def test_fit_keeps_minimum_results_inside_reserve_and_cuts_more_beyond_hard_limit():
    view = {"results": [_item(n) for n in range(1, 7)]}

    def measure(v):
        return 100 * len(v["results"])

    fitted, dropped = fit_search_view("search_documents", view, measure=measure, soft_tokens=100, hard_tokens=300)
    assert len(fitted["results"]) == 3
    assert dropped == {_item(n)["chunk_id"] for n in (4, 5, 6)}

    fitted, dropped = fit_search_view("search_documents", view, measure=measure, soft_tokens=100, hard_tokens=150)
    assert len(fitted["results"]) == 1
    assert len(dropped) == 5


def test_estimate_uses_last_usage_plus_new_messages():
    state = AgentState.new(uuid.uuid4(), uuid.uuid4(), "q", max_steps=1, timeout_s=60)
    state.messages = [{"role": "user", "content": "a" * 1000}, {"role": "tool", "content": "b" * 200}]
    state.last_prompt_tokens, state.measured_messages = 5000, 1

    # Kết quả tool tính theo TOOL_CHARS_PER_TOKEN (2,5 ký tự/token)
    assert estimate_context_tokens(state, []) == 5080


async def test_repeated_search_sends_stub_and_keeps_evidence():
    items = [_item(1), _item(2)]
    _, state = await _run_loop(
        [
            FakeLLMGateway.tool_call("search_documents", query="a"),
            FakeLLMGateway.tool_call("search_documents", query="b"),
            FakeLLMGateway.answer(_FINAL),
        ],
        items,
    )

    first, second = _tool_payloads(state)
    assert all("quote" in r for r in first["results"])
    assert all(r["note"] == DUPLICATE_NOTE for r in second["results"])
    assert state.working_memory[items[0]["chunk_id"]].quote == items[0]["quote"]


async def test_trimmed_chunks_are_not_citable(window):
    items = [_item(n, text_chars=2000) for n in range(1, 9)]
    window(4000)

    _, state = await _run_loop(
        [FakeLLMGateway.tool_call("search_documents", query="a"), FakeLLMGateway.answer(_FINAL)], items
    )

    sent = {r["chunk_id"] for r in _tool_payloads(state)[0]["results"]}
    assert 3 <= len(sent) < 8
    assert set(state.working_memory) == sent
    assert state.context_trimmed_chunks == 8 - len(sent)


async def test_full_context_forces_synthesis_before_another_tool_round(window):
    window(9000)
    first = FakeLLMGateway.tool_call("search_documents", query="a")
    first.usage.prompt_tokens = 6000

    llm, state = await _run_loop([first, FakeLLMGateway.answer(_FINAL)], [_item(1)])

    assert state.termination == TerminationReason.MAX_STEPS_EXCEEDED
    assert state.tool_calls_count == 1
    assert llm.calls[-1]["tools"] is None
    assert state.peak_prompt_tokens == 6000


async def test_zero_window_disables_guard(monkeypatch):
    monkeypatch.setattr(get_settings(), "llm_context_window", 0)
    items = [_item(n, text_chars=2000) for n in range(1, 9)]

    _, state = await _run_loop(
        [FakeLLMGateway.tool_call("search_documents", query="a"), FakeLLMGateway.answer(_FINAL)], items
    )

    assert len(_tool_payloads(state)[0]["results"]) == 8
    assert state.termination == TerminationReason.GOAL_REACHED
