"""Migration 0012 + TurnMetricsRepository: bảng `turn_metrics` ghi/ghi đè theo `turn_id`, ràng buộc mốc."""

from __future__ import annotations

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

import app.modules.registry  # noqa: F401  (đăng ký đủ model cho metadata)
from app.modules.audit.models import TurnMetrics
from app.modules.audit.repositories.turn_metrics_repository import TurnMetricsRepository
from app.modules.audit.services.turn_metrics import TurnMetricsValues
from app.modules.conversation.models import ConversationThread, InteractionTurn
from tests.workspace_seed import _seed

pytestmark = pytest.mark.integration


async def _turn(session):
    env = await _seed(session)
    thread = ConversationThread(workspace_id=env.ws_id, title="t")
    session.add(thread)
    await session.flush()
    turn = InteractionTurn(thread_id=thread.thread_id, user_id=env.analyst_id, user_query="hỏi")
    session.add(turn)
    await session.commit()
    return turn


async def test_upsert_overwrites_same_turn(session):
    turn = await _turn(session)
    repo = TurnMetricsRepository(session)
    await repo.upsert(
        turn_id=turn.turn_id,
        run_id=None,
        model_name="m1",
        values=TurnMetricsValues(total_ms=5000, ttft_ms=100, first_text_ms=900, last_text_ms=4000),
    )
    await session.commit()
    await repo.upsert(
        turn_id=turn.turn_id,
        run_id=None,
        model_name="m2",
        values=TurnMetricsValues(total_ms=7000, tool_ms=300, llm_calls=2),
    )
    await session.commit()

    rows = (await session.execute(select(TurnMetrics))).scalars().all()
    assert len(rows) == 1
    row = rows[0]
    assert row.model_name == "m2" and row.total_ms == 7000 and row.tool_ms == 300 and row.llm_calls == 2
    assert row.ttft_ms is None  # lần ghi sau thay thế hoàn toàn, mốc không đo được là NULL


async def test_marks_must_be_monotonic(session):
    turn = await _turn(session)
    session.add(TurnMetrics(turn_id=turn.turn_id, total_ms=10, ttft_ms=500, first_text_ms=100))
    with pytest.raises(IntegrityError):
        await session.commit()
    await session.rollback()


async def test_delete_turn_cascades(session):
    turn = await _turn(session)
    await TurnMetricsRepository(session).upsert(
        turn_id=turn.turn_id, run_id=None, model_name=None, values=TurnMetricsValues(total_ms=1)
    )
    await session.commit()
    await session.delete(turn)
    await session.commit()
    count = (await session.execute(text("SELECT count(*) FROM turn_metrics"))).scalar_one()
    assert count == 0


async def _run_turn(session, script, query="Xin chào?", **stream_kwargs):
    """Chạy `stream_turn` thật với LLM giả trên DB test; trả (turn_id, các sự kiện)."""
    import uuid

    from app.modules.conversation.services.conversation_service import ConversationService
    from tests.fakes.llm import FakeLLMGateway

    env = await _seed(session)
    thread = ConversationThread(workspace_id=env.ws_id, title="t")
    session.add(thread)
    await session.commit()
    service = ConversationService(llm=FakeLLMGateway(script))
    events = [
        ev
        async for ev in service.stream_turn(env.ws_id, thread.thread_id, env.analyst_id, query, **stream_kwargs)
    ]
    turn_id = uuid.UUID(events[0]["turn_id"])
    return turn_id, events


async def test_chitchat_turn_writes_one_metrics_row(session):
    from tests.fakes.llm import FakeLLMGateway

    turn_id, events = await _run_turn(
        session,
        [FakeLLMGateway.intent("CHITCHAT"), FakeLLMGateway.stream_chunks(["Xin ", "chào"])],
    )
    assert events[-1]["type"] == "final"
    session.expire_all()
    rows = (await session.execute(select(TurnMetrics))).scalars().all()
    assert [r.turn_id for r in rows] == [turn_id]
    row = rows[0]
    assert row.origin == "CHAT" and row.run_id is None and row.total_ms >= 0
    assert row.tool_ms == 0 and row.llm_calls == 0  # fake gateway không đo mốc; vẫn có tổng thời gian


async def test_out_of_scope_turn_writes_metrics(session):
    from tests.fakes.llm import FakeLLMGateway

    turn_id, _ = await _run_turn(session, [FakeLLMGateway.intent("OUT_OF_SCOPE")], query="Thời tiết?")
    session.expire_all()
    row = (await session.execute(select(TurnMetrics).where(TurnMetrics.turn_id == turn_id))).scalar_one()
    assert row.origin == "CHAT" and row.ttft_ms is None and row.total_ms >= 0


async def test_investigate_turn_writes_metrics_with_run_and_origin(session):
    from tests.fakes.llm import FakeLLMGateway

    turn_id, events = await _run_turn(
        session,
        [FakeLLMGateway.intent("INVESTIGATE"), FakeLLMGateway.answer("Phân tích xong.")],
        query="Phân tích dòng tiền?",
        trace_metadata={"origin": "appraisal"},
    )
    assert any(e["type"] == "run_started" for e in events) or events[-1]["type"] in {"final", "error"}
    session.expire_all()
    row = (await session.execute(select(TurnMetrics).where(TurnMetrics.turn_id == turn_id))).scalar_one()
    assert row.origin == "APPRAISAL"
    assert row.run_id is not None
    assert row.total_ms >= 0
