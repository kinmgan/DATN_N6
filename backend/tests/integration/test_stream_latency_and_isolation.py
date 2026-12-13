"""TC_RV_037 (NFR-001: sự kiện đầu <= 2s) và TC_RV_048 (nhiều analyst hỏi đồng thời không lẫn trạng thái).

LLM là FakeLLMGateway; các lượt dùng intent OUT_OF_SCOPE nên không gọi công cụ/LLM thật.
"""

from __future__ import annotations

import asyncio
import time
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import session_scope
from app.infrastructure.observability import get_telemetry
from app.modules.conversation.models import ConversationThread, InteractionTurn
from app.modules.conversation.services.conversation_service import ConversationService
from tests.fakes.llm import FakeLLMGateway
from tests.integration.test_w9_analyst_api import _seed_two_workspaces

pytestmark = pytest.mark.integration


class _SlowFirstCallLLM(FakeLLMGateway):
    """Call 1 (Intent Gate) mất 3 giây: sự kiện đầu vẫn phải tới trước đó."""

    async def chat(self, *args, **kwargs):
        await asyncio.sleep(3)
        return await super().chat(*args, **kwargs)


async def test_rv037_first_event_arrives_before_llm_call(session: AsyncSession):
    env = await _seed_two_workspaces(session)
    thread = ConversationThread(workspace_id=env.ws_1.workspace_id, title="latency")
    session.add(thread)
    await session.commit()

    await asyncio.to_thread(get_telemetry)  # giống lifespan: client telemetry đã được khởi tạo từ lúc server chạy
    service = ConversationService(llm=_SlowFirstCallLLM([FakeLLMGateway.intent("OUT_OF_SCOPE", logprob=-0.01)]))
    stream = service.stream_turn(env.ws_1.workspace_id, thread.thread_id, env.a1.user_id, "Xin chào?")

    started = time.perf_counter()
    first = await stream.__anext__()
    elapsed = time.perf_counter() - started
    await stream.aclose()

    assert first["type"] == "turn_started"
    assert elapsed <= 2.0, f"sự kiện đầu tới sau {elapsed:.2f}s (NFR-001 yêu cầu <= 2s)"


async def _run_turn(service: ConversationService, ws_id, thread_id, user_id, query) -> list[dict]:
    return [ev async for ev in service.stream_turn(ws_id, thread_id, user_id, query)]


async def test_rv048_concurrent_turns_keep_state_isolated(session: AsyncSession):
    env = await _seed_two_workspaces(session)
    t1 = ConversationThread(workspace_id=env.ws_1.workspace_id, title="ws1")
    t2 = ConversationThread(workspace_id=env.ws_2.workspace_id, title="ws2")
    t1b = ConversationThread(workspace_id=env.ws_1.workspace_id, title="ws1-b")
    session.add_all([t1, t2, t1b])
    await session.commit()
    ids = {
        "t1": (t1.thread_id, env.ws_1.workspace_id, env.a1.user_id),
        "t2": (t2.thread_id, env.ws_2.workspace_id, env.a2.user_id),
        "t1b": (t1b.thread_id, env.ws_1.workspace_id, env.a1.user_id),
    }

    def svc():
        return ConversationService(llm=FakeLLMGateway([FakeLLMGateway.intent("OUT_OF_SCOPE", logprob=-0.01)]))

    results = await asyncio.gather(
        *(
            _run_turn(svc(), ws_id, thread_id, user_id, f"câu hỏi {name}")
            for name, (thread_id, ws_id, user_id) in ids.items()
        )
    )

    seen_turns: set[str] = set()
    for (name, (thread_id, _ws, _user)), events in zip(ids.items(), results, strict=True):
        started = events[0]
        assert started["type"] == "turn_started"
        assert started["thread_id"] == str(thread_id)
        assert started["user_query"] == f"câu hỏi {name}"
        assert events[-1]["type"] != "error", events
        seen_turns.add(started["turn_id"])
    assert len(seen_turns) == 3  # mỗi lượt một turn_id riêng

    async with session_scope() as s:
        rows = (await s.execute(select(InteractionTurn.turn_id, InteractionTurn.thread_id, InteractionTurn.user_id, InteractionTurn.user_query))).all()
    by_turn = {str(r.turn_id): r for r in rows}
    for (name, (thread_id, _ws, user_id)), events in zip(ids.items(), results, strict=True):
        row = by_turn[events[0]["turn_id"]]
        assert row.thread_id == thread_id
        assert row.user_id == user_id
        assert row.user_query == f"câu hỏi {name}"
        assert isinstance(uuid.UUID(str(row.turn_id)), uuid.UUID)


async def test_rv037_lifespan_warms_up_telemetry_client(monkeypatch: pytest.MonkeyPatch):
    """Khởi tạo Langfuse lười mất ~2s ở lượt hỏi đầu tiên; lifespan phải khởi tạo trước."""
    from unittest.mock import AsyncMock, MagicMock

    import app.run_api as run_api

    calls: list[str] = []
    fake_telemetry = MagicMock()
    monkeypatch.setattr(run_api, "get_telemetry", lambda: calls.append("telemetry") or fake_telemetry)
    monkeypatch.setattr(run_api, "get_storage", lambda: MagicMock(ensure_bucket=AsyncMock()))
    monkeypatch.setattr(run_api, "get_external_gateway", lambda: MagicMock(aclose=AsyncMock()))
    monkeypatch.setattr(run_api, "close_redis", AsyncMock())
    monkeypatch.setattr(run_api, "dispose_engine", AsyncMock())

    async with run_api.lifespan(MagicMock()):
        assert calls.count("telemetry") >= 1  # đã gọi trước khi nhận request đầu tiên
