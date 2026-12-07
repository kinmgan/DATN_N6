"""AI-05 (phần A): điều kiện cần để vLLM tái dùng KV cache - prefix phải giống hệt giữa các lời gọi.

Prefix caching so khớp từ token đầu tiên, nên chỉ cần một ký tự đổi ở phía trước là mất cache phần sau.
Test này kiểm tra ở mức `messages` + `tools` gửi đi (tất định, không cần GPU). Tỷ lệ cache hit thật còn phụ
thuộc chat template của mô hình: đo bằng `scripts/measure_prefix_cache.py` trên vLLM.
"""

from __future__ import annotations

import json
import uuid
from unittest.mock import AsyncMock

import pytest

from app.core.enums import TurnStatus
from app.modules.conversation.models import InteractionTurn
from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.prompts import (
    SYSTEM_PROMPT,
    build_intent_gate_messages,
    build_shared_prefix_messages,
    build_system_prompt_with_workspace,
    format_workspace_context_header,
)
from app.modules.investigation.agent.state import AgentState
from app.modules.investigation.services.investigation_service import (
    _inject_workspace_header_into_messages,
)
from app.modules.investigation.tools import build_default_tools
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from tests.fakes.llm import FakeLLMGateway

_FINAL = '{"final_answer": "Xong", "insufficient_evidence": false, "evidences": []}'


class _EchoTool(BaseTool):
    name = "search_documents"
    description = "tool giả"
    parameters = {"type": "object", "properties": {"query": {"type": "string"}}}

    async def run(self, **kwargs):
        return ToolResult(content={"query": kwargs.get("query"), "text": "doanh thu 100"})


def _dump(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def _assert_append_only(calls: list[dict]) -> None:
    assert len(calls) >= 2
    for before, after in zip(calls, calls[1:], strict=False):
        head = after["messages"][: len(before["messages"])]
        assert _dump(head) == _dump(before["messages"]), "message đã gửi bị sửa -> mất prefix cache"
        assert len(after["messages"]) > len(before["messages"])


def _history() -> list[InteractionTurn]:
    return [InteractionTurn(user_query="Câu trước?", final_answer="Trả lời trước.", status=TurnStatus.COMPLETED)]


async def _run(script, *, max_steps: int = 6) -> FakeLLMGateway:
    llm = FakeLLMGateway(script)
    base = build_shared_prefix_messages(SYSTEM_PROMPT, _history(), "Doanh thu bao nhiêu?")
    state = AgentState.new(
        uuid.uuid4(), uuid.uuid4(), "Doanh thu bao nhiêu?", max_steps=max_steps, timeout_s=60, base_messages=base
    )
    _inject_workspace_header_into_messages(state.messages, "[HỒ SƠ] Cty A", "Doanh thu bao nhiêu?")
    async for _ in AgentLoop(llm, tools=[_EchoTool()]).run(state):
        pass
    return llm


async def test_agent_steps_only_append_and_keep_same_tools():
    llm = await _run(
        [
            FakeLLMGateway.tool_call("search_documents", query="doanh thu"),
            FakeLLMGateway.tool_call("search_documents", query="lợi nhuận"),
            FakeLLMGateway.answer(_FINAL),
        ]
    )
    assert len(llm.calls) == 3
    _assert_append_only(llm.calls)
    assert len({_dump(c["tools"]) for c in llm.calls}) == 1


async def test_json_repair_and_forced_synthesis_only_append():
    repair = await _run(
        [
            FakeLLMGateway.tool_call("search_documents", query="a"),
            FakeLLMGateway.answer("không phải JSON"),
            FakeLLMGateway.answer(_FINAL),
        ]
    )
    _assert_append_only(repair.calls)

    forced = await _run(
        [FakeLLMGateway.tool_call("search_documents", query="a"), FakeLLMGateway.answer(_FINAL)],
        max_steps=1,
    )
    _assert_append_only(forced.calls)


def test_intent_gate_only_appends_to_base_messages():
    base = build_shared_prefix_messages(SYSTEM_PROMPT, _history(), "Câu mới?")
    snapshot = _dump(base)
    gate = build_intent_gate_messages(base)
    assert _dump(gate[: len(base)]) == snapshot
    assert _dump(base) == snapshot  # không mutate


def test_history_of_next_turn_extends_previous_turn():
    """Lượt sau chứa nguyên vẹn system + lịch sử + câu hỏi của lượt trước."""
    first = build_shared_prefix_messages(SYSTEM_PROMPT, _history(), "Câu 2?")
    turns = _history() + [InteractionTurn(user_query="Câu 2?", final_answer="Đáp 2.", status=TurnStatus.COMPLETED)]
    second = build_shared_prefix_messages(SYSTEM_PROMPT, turns, "Câu 3?")
    assert second[: len(first)] == first


def test_workspace_system_prompt_is_deterministic():
    kwargs = {"workspace_id": uuid.UUID(int=1), "company_name": "Cty A", "requested_amount": 5_000_000_000}
    one = build_system_prompt_with_workspace(format_workspace_context_header(**kwargs))
    two = build_system_prompt_with_workspace(format_workspace_context_header(**kwargs))
    assert one == two
    assert one.startswith(SYSTEM_PROMPT)  # phần chung mọi hồ sơ nằm trước phần riêng

    messages = [{"role": "system", "content": one}]
    _inject_workspace_header_into_messages(messages, format_workspace_context_header(**kwargs), "q")
    assert messages[0]["content"] == one  # tiêm lại không nhân đôi header


@pytest.mark.parametrize("attr", ["name", "spec"])
def test_tool_specs_do_not_depend_on_workspace_or_run(attr):
    embedder = AsyncMock()
    a = build_default_tools(uuid.uuid4(), run_id=uuid.uuid4(), embedder=embedder)
    b = build_default_tools(uuid.uuid4(), run_id=uuid.uuid4(), embedder=embedder)
    read = (lambda t: t.name) if attr == "name" else (lambda t: t.spec())
    assert _dump([read(t) for t in a]) == _dump([read(t) for t in b])
