"""Hồi quy ConversationService.stream_turn: tham số tùy chọn (lượt sinh nền) không đổi hành vi chat."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

from app.core.config import get_settings
from app.core.enums import TurnStatus
from app.modules.conversation.models import ConversationThread, InteractionTurn
from app.modules.conversation.repositories.conversation_repository import (
    ConversationThreadRepository,
    InteractionTurnRepository,
)


def _patch_stream_env(monkeypatch):
    """Dựng môi trường giả cho stream_turn (giống test_conversation.py), trả (ws_id, thread_id, user_id, history_calls, hook_log)."""
    from contextlib import asynccontextmanager

    ws_id, thread_id, user_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    now = datetime.now(UTC)
    thread = ConversationThread(thread_id=thread_id, workspace_id=ws_id, title="t", created_at=now, updated_at=now)
    turns: dict[uuid.UUID, InteractionTurn] = {}
    history_calls: list[int] = []

    @asynccontextmanager
    async def fake_scope():
        yield AsyncMock()

    for mod in (
        "app.modules.conversation.services.conversation_service",
        "app.modules.investigation.services.investigation_service",
    ):
        monkeypatch.setattr(f"{mod}.session_scope", fake_scope)

    async def get_thread(self, tid, wid):
        return thread if (tid, wid) == (thread_id, ws_id) else None

    async def touch(self, tid):
        return None

    async def list_recent(self, tid, limit=6):
        history_calls.append(limit)
        return []

    async def create(self, **kw):
        t = InteractionTurn(
            turn_id=uuid.uuid4(), thread_id=kw["thread_id"], user_id=kw["user_id"], user_query=kw["user_query"],
            final_answer=kw.get("final_answer"), status=kw.get("status", TurnStatus.PROCESSING), created_at=datetime.now(UTC),
        )
        turns[t.turn_id] = t
        return t

    async def get(self, tid):
        return turns.get(tid)

    async def get_or_raise(self, tid):
        return turns[tid]

    async def update(self, obj, **values):
        for k, v in values.items():
            setattr(obj, k, v)
        return obj

    monkeypatch.setattr(ConversationThreadRepository, "get_by_id_and_workspace", get_thread)
    monkeypatch.setattr(ConversationThreadRepository, "touch", touch)
    monkeypatch.setattr(InteractionTurnRepository, "list_recent_completed_by_thread", list_recent)
    monkeypatch.setattr(InteractionTurnRepository, "create", create)
    monkeypatch.setattr(InteractionTurnRepository, "get", get)
    monkeypatch.setattr(InteractionTurnRepository, "get_or_raise", get_or_raise)
    monkeypatch.setattr(InteractionTurnRepository, "update", update)
    return ws_id, thread_id, user_id, history_calls


async def test_stream_turn_default_behaviour_unchanged(monkeypatch):
    """Không truyền cờ mới: vẫn chạy Intent Gate (có status + 1 LLM call), nạp lịch sử, không gọi hook."""
    from app.modules.conversation.services.conversation_service import ConversationService
    from tests.fakes import FakeLLMGateway

    ws_id, thread_id, user_id, history_calls = _patch_stream_env(monkeypatch)
    llm = FakeLLMGateway([FakeLLMGateway.answer("OUT_OF_SCOPE")])
    events = [ev async for ev in ConversationService(llm=llm).stream_turn(ws_id, thread_id, user_id, "Hôm nay mưa không?")]
    assert [e["type"] for e in events] == ["turn_started", "status", "intent_decided", "token", "final"]
    assert events[2]["intent"] == "OUT_OF_SCOPE" and len(llm.calls) == 1
    assert history_calls == [get_settings().intent_history_max_turns]


async def test_stream_turn_force_intent_skips_gate_and_no_history_and_hook(monkeypatch):
    from app.modules.conversation.services.conversation_service import ConversationService

    ws_id, thread_id, user_id, history_calls = _patch_stream_env(monkeypatch)
    gate = MagicMock()
    gate.classify = AsyncMock(side_effect=AssertionError("không được gọi Intent Gate"))
    inv_calls: dict = {}

    async def fake_exec(**kwargs):
        inv_calls.update(kwargs)
        yield {"type": "final", "turn": {}, "run_id": None, "termination": None}

    inv = MagicMock()
    inv.execute_step0_for_turn = lambda **kw: fake_exec(**kw)
    hook = AsyncMock()
    svc = ConversationService(intent_gate=gate, investigation_service=inv, llm=MagicMock())
    events = [
        ev
        async for ev in svc.stream_turn(
            ws_id, thread_id, user_id, "Câu hỏi sinh nền",
            force_intent="INVESTIGATE", use_history=False,
            trace_metadata={"origin": "appraisal", "section_id": "s1"}, on_turn_created=hook,
        )
    ]
    assert [e["type"] for e in events] == ["turn_started", "intent_decided", "final"]
    assert events[1]["intent"] == "INVESTIGATE"
    gate.classify.assert_not_awaited()
    assert history_calls == []  # không nạp lịch sử
    hook.assert_awaited_once()
    assert inv_calls["query"] == "Câu hỏi sinh nền" and inv_calls["base_messages"]
