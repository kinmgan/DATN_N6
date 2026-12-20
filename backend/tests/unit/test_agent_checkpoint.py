"""AI-03 Tier 2: lưu / đọc checkpoint và vòng đời checkpoint của một lượt điều tra."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from app.core.enums import TurnStatus
from app.modules.conversation.models import InteractionTurn
from app.modules.investigation.agent import checkpoint
from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.state import (
    AgentState,
    CalculationMemoryItem,
    ChunkMemoryItem,
    ExternalRecordMemoryItem,
)
from app.modules.investigation.services import investigation_service
from app.modules.investigation.services.investigation_service import InvestigationService
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from tests.fakes.llm import FakeLLMGateway


class _FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}
        self.ttl: dict[str, int] = {}

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.data[key] = value
        self.ttl[key] = ex or -1

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def mget(self, keys: list[str]) -> list[str | None]:
        return [self.data.get(k) for k in keys]

    async def delete(self, key: str) -> None:
        self.data.pop(key, None)


class _BrokenRedis:
    def __getattr__(self, name: str):
        async def _fail(*args: Any, **kwargs: Any):
            raise ConnectionError("redis down")

        return _fail


def _use(monkeypatch: pytest.MonkeyPatch, redis: Any, ttl: int = 600) -> None:
    monkeypatch.setattr(checkpoint, "get_redis", lambda: redis)
    monkeypatch.setattr(
        checkpoint, "get_settings", lambda: SimpleNamespace(agent_checkpoint_ttl_seconds=ttl)
    )


@pytest.fixture
def redis(monkeypatch) -> _FakeRedis:
    fake = _FakeRedis()
    _use(monkeypatch, fake)
    return fake


class _SearchTool(BaseTool):
    name = "search_documents"
    description = "stub"
    parameters: dict[str, Any] = {"type": "object", "properties": {}}

    def __init__(self, cancel_on_call: int | None = None) -> None:
        self.calls = 0
        self.cancel_on_call = cancel_on_call

    async def run(self, **kwargs: Any) -> ToolResult:
        self.calls += 1
        if self.calls == self.cancel_on_call:
            raise asyncio.CancelledError()
        return ToolResult(
            content={"ok": True},
            sources=[{"chunk_id": str(uuid.uuid4()), "doc_title": "BCTC 2024", "quote": "x"}],
        )


def _state() -> AgentState:
    return AgentState.new(uuid.uuid4(), uuid.uuid4(), "Doanh thu 2024?", max_steps=6, timeout_s=60)


async def test_round_trip_restores_state_with_a_fresh_deadline(redis):
    state = _state()
    chunk_id, record_id, turn_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    state.messages = [{"role": "user", "content": "Doanh thu 2024?"}]
    state.step, state.tool_calls_count = 2, 3
    state.deadline_monotonic = 0.0  # đã hết hạn trước khi lưu
    state.working_memory[str(chunk_id)] = ChunkMemoryItem(
        chunk_id, uuid.uuid4(), uuid.uuid4(), "BCTC 2024", None, "workspace", 3, "trích dẫn", 0.2
    )
    state.external_records[str(record_id)] = ExternalRecordMemoryItem(
        record_id, "CIC", "0101", "Nhóm 1"
    )
    state.calculations.append(CalculationMemoryItem("D/E", "a / b", {"a": 2.0, "b": 1.0}, 2.0))
    steps_log = [{"type": "step", "step": 1, "phase": "cic_confirmation_required"}]

    await checkpoint.save_checkpoint(state, turn_id=turn_id, steps_log=steps_log)
    saved = await checkpoint.load_checkpoint(state.run_id)
    restored = saved.to_state(max_steps=6, timeout_s=60, max_tool_calls=7)

    assert saved.turn_id == turn_id
    assert saved.needs_cic_confirmation
    for name in (
        "run_id",
        "workspace_id",
        "user_query",
        "messages",
        "step",
        "tool_calls_count",
        "working_memory",
        "external_records",
        "calculations",
    ):
        assert getattr(restored, name) == getattr(state, name), name
    assert restored.check_limits() is None
    assert redis.ttl[f"agent:ckpt:{state.run_id}"] == 600
    assert await checkpoint.has_checkpoints([state.run_id, uuid.uuid4()]) == {state.run_id}


@pytest.mark.parametrize("raw", ['{"version": 999}', "không phải json", '{"version": 1}'])
async def test_unusable_checkpoint_is_ignored(redis, raw):
    run_id = uuid.uuid4()
    redis.data[f"agent:ckpt:{run_id}"] = raw

    assert await checkpoint.load_checkpoint(run_id) is None


async def test_redis_outage_and_disabled_ttl_never_raise(monkeypatch):
    _use(monkeypatch, _BrokenRedis())
    state = _state()
    await checkpoint.save_checkpoint(state, turn_id=uuid.uuid4())
    await checkpoint.delete_checkpoint(state.run_id)
    assert await checkpoint.load_checkpoint(state.run_id) is None
    assert await checkpoint.has_checkpoints([state.run_id]) == set()

    disabled = _FakeRedis()
    _use(monkeypatch, disabled, ttl=0)
    await checkpoint.save_checkpoint(state, turn_id=uuid.uuid4())
    assert disabled.data == {}


async def test_cancel_during_a_tool_keeps_the_previous_step_checkpoint(redis):
    turn_id = uuid.uuid4()
    llm = FakeLLMGateway(
        [
            # Hai truy vấn khác nhau: lệnh search trùng hệt sẽ không được chạy lại
            FakeLLMGateway.tool_call("search_documents", query="doanh thu 2024"),
            FakeLLMGateway.tool_call("search_documents", query="lợi nhuận 2024"),
        ]
    )
    state = _state()

    async def _save(current: AgentState) -> None:
        await checkpoint.save_checkpoint(current, turn_id=turn_id)

    loop = AgentLoop(llm, tools=[_SearchTool(cancel_on_call=2)], on_checkpoint=_save)
    with pytest.raises(asyncio.CancelledError):
        async for _ in loop.run(state):
            pass

    saved = await checkpoint.load_checkpoint(state.run_id)
    assert (saved.step, saved.tool_calls_count) == (1, 1)
    requested = [c["id"] for m in saved.messages for c in m.get("tool_calls", [])]
    answered = [m["tool_call_id"] for m in saved.messages if m["role"] == "tool"]
    assert requested == answered != []


def _service(monkeypatch, llm, run_id: uuid.UUID, turn_id: uuid.UUID) -> InvestigationService:
    service = InvestigationService(llm=llm)
    turn = InteractionTurn(
        turn_id=turn_id,
        thread_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        investigation_run_id=run_id,
        user_query="Doanh thu 2024?",
        final_answer="ok",
        status=TurnStatus.COMPLETED,
        created_at=datetime.now(UTC),
    )
    monkeypatch.setattr(service, "start_run_for_turn", AsyncMock(return_value=run_id))
    monkeypatch.setattr(service, "load_workspace_context_header", AsyncMock(return_value=None))
    monkeypatch.setattr(service, "complete_run_and_turn", AsyncMock(return_value=turn))
    monkeypatch.setattr(service, "fail_run_and_turn", AsyncMock())
    monkeypatch.setattr(service, "enrich_runs_for_turns", AsyncMock(return_value={}))
    monkeypatch.setattr(
        investigation_service, "_init_default_tools", lambda *a, **k: [_SearchTool()]
    )
    return service


@pytest.mark.parametrize("llm_fails", [True, False])
async def test_service_keeps_checkpoint_only_for_unfinished_runs(monkeypatch, redis, llm_fails):
    run_id, turn_id = uuid.uuid4(), uuid.uuid4()
    last = (
        FakeLLMGateway.stream_chunks([], error_after_chunk=RuntimeError("down"))
        if llm_fails
        else FakeLLMGateway.answer('{"final_answer": "150 tỷ", "evidences": []}')
    )
    llm = FakeLLMGateway([FakeLLMGateway.tool_call("search_documents"), last])
    service = _service(monkeypatch, llm, run_id, turn_id)

    events = [
        ev
        async for ev in service.execute_step0_for_turn(
            turn_id=turn_id,
            workspace_id=uuid.uuid4(),
            query="Doanh thu 2024?",
            base_messages=[{"role": "user", "content": "Doanh thu 2024?"}],
        )
    ]

    saved = await checkpoint.load_checkpoint(run_id)
    if llm_fails:
        assert events[-1]["type"] == "error"
        assert saved.step == 1
        assert [e["phase"] for e in saved.steps_log] == ["thinking_step_0", "tool_execution"]
    else:
        assert events[-1]["type"] == "final"
        assert saved is None


async def test_restored_state_at_the_step_limit_goes_to_forced_synthesis():
    llm = FakeLLMGateway([FakeLLMGateway.answer('{"final_answer": "150 tỷ", "evidences": []}')])
    state = _state()
    state.step = state.max_steps
    state.messages = [{"role": "user", "content": "Doanh thu 2024?"}]
    tool = _SearchTool()

    events = [ev async for ev in AgentLoop(llm, tools=[tool]).run(state)]

    assert events[0]["phase"] == "force_final_synthesis"
    assert (state.final_answer, tool.calls) == ("150 tỷ", 0)
