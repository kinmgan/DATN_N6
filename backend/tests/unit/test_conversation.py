"""Unit tests cho module conversation (DTOs, mock reply, service logic)."""

from __future__ import annotations

import math
import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.core.config import get_settings
from app.core.enums import FeedbackReason, RatingEnum, TurnStatus
from app.core.exceptions import BadRequestError, NotFoundError
from app.infrastructure.llm_gateway.client import OpenAICompatLLMGateway
from app.infrastructure.observability.telemetry import get_telemetry
from app.modules.conversation.dtos.conversation import (
    BookmarkCreate,
    FeedbackCreate,
    ThreadCreate,
    ThreadDetailOut,
    TurnCreate,
)
from app.modules.conversation.models import (
    Bookmark,
    ConversationThread,
    Feedback,
    InteractionTurn,
)
from app.modules.conversation.services.conversation_service import (
    ConversationService,
    generate_mock_turn_answer,
)
from app.modules.conversation.services.intent_gate_service import (
    OUT_OF_SCOPE_DETERMINISTIC_MESSAGE,
    IntentGateService,
)
from app.modules.investigation.agent.prompts import (
    SYSTEM_PROMPT,
    build_shared_prefix_messages,
)
from tests.fakes import FakeLLMGateway


def test_dto_validations():
    # ThreadCreate mặc định None
    tc = ThreadCreate()
    assert tc.title is None
    assert tc.initial_query is None

    # TurnCreate bắt buộc query min_length=1
    with pytest.raises(ValidationError):
        TurnCreate(query="")

    turn_in = TurnCreate(query="Kiểm tra hạn mức tín dụng")
    assert turn_in.query == "Kiểm tra hạn mức tín dụng"


def test_generate_mock_turn_answer():
    q = "Doanh thu năm 2023 là bao nhiêu?"
    ans = generate_mock_turn_answer(q)
    assert "[Phản hồi mô phỏng]" in ans
    assert f'> "{q}"' in ans


@pytest.mark.asyncio
async def test_service_create_thread_title_and_initial_turn():
    session = AsyncMock()
    svc = ConversationService(session)

    ws_id = uuid.uuid4()
    user_id = uuid.uuid4()
    now = datetime.now(UTC)

    async def fake_thread_create(**kwargs):
        return ConversationThread(
            thread_id=uuid.uuid4(),
            workspace_id=kwargs["workspace_id"],
            title=kwargs["title"],
            created_at=now,
            updated_at=now,
        )

    async def fake_turn_create(**kwargs):
        return InteractionTurn(
            turn_id=uuid.uuid4(),
            thread_id=kwargs["thread_id"],
            user_id=kwargs["user_id"],
            investigation_run_id=None,
            user_query=kwargs["user_query"],
            final_answer=kwargs["final_answer"],
            status=kwargs["status"],
            created_at=now,
        )

    svc.threads.create = AsyncMock(side_effect=fake_thread_create)
    svc.turns.create = AsyncMock(side_effect=fake_turn_create)

    # 1. Tạo thread rỗng -> title mặc định, không tạo turn
    res_empty = await svc.create_thread(ws_id, user_id, ThreadCreate())
    assert isinstance(res_empty, ThreadDetailOut)
    assert res_empty.title == "Cuộc trò chuyện mới"
    assert res_empty.turns == []
    svc.turns.create.assert_not_called()

    # 2. Tạo thread kèm initial_query dài hơn 80 ký tự và không truyền title -> cắt 80 ký tự + tạo turn đầu tiên
    long_q = "Phân tích chi tiết khả năng trả nợ ngắn hạn và dài hạn của doanh nghiệp trong giai đoạn 2023-2025"
    res_with_q = await svc.create_thread(ws_id, user_id, ThreadCreate(initial_query=long_q))
    assert res_with_q.title == long_q[:80]
    assert len(res_with_q.turns) == 1
    assert res_with_q.turns[0].user_query == long_q
    assert res_with_q.turns[0].status == TurnStatus.COMPLETED
    assert long_q in (res_with_q.turns[0].final_answer or "")


@pytest.mark.asyncio
async def test_service_get_and_create_turn_errors():
    session = AsyncMock()
    svc = ConversationService(session)
    svc.threads.get_by_id_and_workspace = AsyncMock(return_value=None)

    ws_id = uuid.uuid4()
    t_id = uuid.uuid4()
    u_id = uuid.uuid4()

    # Thread không tồn tại -> NotFoundError
    with pytest.raises(NotFoundError):
        await svc.get_thread_detail(ws_id, t_id)

    with pytest.raises(NotFoundError):
        await svc.create_turn(ws_id, t_id, u_id, TurnCreate(query="Hỏi"))

    # Thread tồn tại nhưng query toàn khoảng trắng -> BadRequestError
    svc.threads.get_by_id_and_workspace = AsyncMock(
        return_value=ConversationThread(thread_id=t_id, workspace_id=ws_id, title="T")
    )
    with pytest.raises(BadRequestError):
        await svc.create_turn(ws_id, t_id, u_id, TurnCreate(query="   "))


def test_llm_gateway_params_and_telemetry_noop():
    gw = OpenAICompatLLMGateway()

    # 1. Truyền enable_thinking=False + extra_body giữ nguyên khoá khác
    params = gw._params(
        {
            "enable_thinking": False,
            "temperature": 0.0,
            "max_tokens": 16,
            "extra_body": {"custom_flag": True},
        }
    )
    assert params["temperature"] == 0.0
    assert params["max_tokens"] == 16
    assert params["extra_body"] == {
        "custom_flag": True,
        "chat_template_kwargs": {"enable_thinking": False},
    }

    # 2. Telemetry trace nhận id=str(turn_id) và hoạt động an toàn ở chế độ _Noop
    turn_id = str(uuid.uuid4())
    trace = get_telemetry().trace("interaction_turn", id=turn_id, user_id="u1")
    if not get_telemetry().enabled:
        assert trace.id == turn_id
    span = trace.span(name="intent_gate", input={"messages_count": 2})
    span.end(output={"intent": "INVESTIGATE"})


@pytest.mark.asyncio
async def test_intent_gate_service_classifications(monkeypatch: pytest.MonkeyPatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "enable_intent_gate", True)
    monkeypatch.setattr(settings, "intent_confidence_threshold", 0.75)

    base_msgs = build_shared_prefix_messages(
        SYSTEM_PROMPT, [], "Thời tiết Hà Nội hôm nay thế nào?"
    )
    trace = get_telemetry().trace("interaction_turn", id=str(uuid.uuid4()))

    # 1. Nhánh OUT_OF_SCOPE đủ ngưỡng tin cậy (logprob = -0.05 -> p ~ 0.9512 >= 0.75)
    llm_oos_high = FakeLLMGateway(
        [
            FakeLLMGateway.answer(
                "OUT_OF_SCOPE",
                logprobs={"content": [{"token": "OUT_OF_SCOPE", "logprob": -0.05}]},
                cached_tokens=120,
            )
        ]
    )
    gate = IntentGateService(llm=llm_oos_high)
    dec_oos = await gate.classify(base_messages=base_msgs, tools=None, trace=trace)
    assert dec_oos.intent == "OUT_OF_SCOPE"
    assert dec_oos.fallback_applied is False
    assert math.isclose(dec_oos.confidence, math.exp(-0.05), rel_tol=1e-4)
    assert len(base_msgs) == 2  # Không mutate base_messages gốc
    assert len(llm_oos_high.calls[0]["messages"]) == 3  # Có nối hậu tố phân loại
    assert llm_oos_high.calls[0]["params"]["enable_thinking"] is False
    assert "ngoài phạm vi" in OUT_OF_SCOPE_DETERMINISTIC_MESSAGE

    # 2. Nhánh OUT_OF_SCOPE nhưng xác suất thấp hơn ngưỡng (logprob = -0.60 -> p ~ 0.5488 < 0.75) -> Fail-open về INVESTIGATE
    llm_oos_low = FakeLLMGateway(
        [
            FakeLLMGateway.answer(
                "OUT_OF_SCOPE",
                logprobs={"content": [{"token": "OUT_OF_SCOPE", "logprob": -0.60}]},
            )
        ]
    )
    dec_failopen = await IntentGateService(llm=llm_oos_low).classify(
        base_messages=base_msgs, tools=None, trace=trace
    )
    assert dec_failopen.intent == "INVESTIGATE"
    assert dec_failopen.fallback_applied is True
    assert dec_failopen.confidence < 0.75

    # 3. Nhánh CHITCHAT đủ ngưỡng tin cậy (cả khi có logprobs >= 0.75 và khi logprobs=None) -> giữ CHITCHAT
    llm_chitchat_high = FakeLLMGateway(
        [
            FakeLLMGateway.answer(
                "CHITCHAT",
                logprobs={"content": [{"token": "CHITCHAT", "logprob": -0.04}]},
            )
        ]
    )
    dec_chat_high = await IntentGateService(llm=llm_chitchat_high).classify(
        base_messages=base_msgs, tools=None, trace=trace
    )
    assert dec_chat_high.intent == "CHITCHAT"
    assert dec_chat_high.fallback_applied is False
    assert math.isclose(dec_chat_high.confidence, math.exp(-0.04), rel_tol=1e-4)

    llm_chitchat_low = FakeLLMGateway(
        [
            FakeLLMGateway.answer(
                "CHITCHAT",
                logprobs={"content": [{"token": "CHITCHAT", "logprob": -0.50}]},
            )
        ]
    )
    dec_chat_low = await IntentGateService(llm=llm_chitchat_low).classify(
        base_messages=base_msgs, tools=None, trace=trace
    )
    assert dec_chat_low.intent == "INVESTIGATE"
    assert dec_chat_low.fallback_applied is True

    llm_chitchat = FakeLLMGateway([FakeLLMGateway.answer("CHITCHAT", logprobs=None)])
    dec_chat = await IntentGateService(llm=llm_chitchat).classify(
        base_messages=base_msgs, tools=None, trace=trace
    )
    assert dec_chat.intent == "CHITCHAT"
    assert dec_chat.confidence == 1.0
    assert dec_chat.fallback_applied is False

    # 4. Nhãn rác / không hợp lệ -> Fail-open về INVESTIGATE
    llm_invalid = FakeLLMGateway([FakeLLMGateway.answer("UNKNOWN_LABEL")])
    dec_invalid = await IntentGateService(llm=llm_invalid).classify(
        base_messages=base_msgs, tools=None, trace=trace
    )
    assert dec_invalid.intent == "INVESTIGATE"
    assert dec_invalid.fallback_applied is True

    # 5. Khi enable_intent_gate = False -> Bypass Call 1, trả thẳng INVESTIGATE
    monkeypatch.setattr(settings, "enable_intent_gate", False)
    llm_bypass = FakeLLMGateway([FakeLLMGateway.answer("OUT_OF_SCOPE")])
    dec_bypass = await IntentGateService(llm=llm_bypass).classify(
        base_messages=base_msgs, tools=None, trace=trace
    )
    assert dec_bypass.intent == "INVESTIGATE"
    assert dec_bypass.raw_output == "BYPASSED"
    assert dec_bypass.confidence == 1.0
    assert len(llm_bypass.calls) == 0


@pytest.mark.asyncio
async def test_stream_turn_branches_and_cancel(monkeypatch: pytest.MonkeyPatch):
    from contextlib import asynccontextmanager

    from app.core.enums import RunStatus, TerminationReason
    from app.modules.conversation.repositories.conversation_repository import (
        ConversationThreadRepository,
        InteractionTurnRepository,
    )
    from app.modules.investigation.models import InvestigationRun
    from app.modules.investigation.repositories.investigation_repository import (
        InvestigationRunRepository,
    )

    ws_id = uuid.uuid4()
    thread_id = uuid.uuid4()
    user_id = uuid.uuid4()
    now = datetime.now(UTC)

    thread_store = ConversationThread(
        thread_id=thread_id,
        workspace_id=ws_id,
        title="Thẩm định",
        created_at=now,
        updated_at=now,
    )
    turns_db: dict[uuid.UUID, InteractionTurn] = {}
    runs_db: dict[uuid.UUID, InvestigationRun] = {}

    @asynccontextmanager
    async def fake_session_scope():
        yield AsyncMock()

    monkeypatch.setattr(
        "app.modules.conversation.services.conversation_service.session_scope",
        fake_session_scope,
    )
    monkeypatch.setattr(
        "app.modules.investigation.services.investigation_service.session_scope",
        fake_session_scope,
    )

    async def fake_get_thread(self, tid: uuid.UUID, wid: uuid.UUID):
        if tid == thread_id and wid == ws_id:
            return thread_store
        return None

    async def fake_touch_thread(self, tid: uuid.UUID):
        thread_store.updated_at = datetime.now(UTC)

    async def fake_list_recent(self, tid: uuid.UUID, limit: int = 6):
        completed = [
            t
            for t in turns_db.values()
            if t.thread_id == tid and t.status == TurnStatus.COMPLETED
        ]
        return completed[-limit:]

    async def fake_create_turn(self, **kwargs):
        t = InteractionTurn(
            turn_id=uuid.uuid4(),
            thread_id=kwargs["thread_id"],
            user_id=kwargs["user_id"],
            investigation_run_id=kwargs.get("investigation_run_id"),
            user_query=kwargs["user_query"],
            final_answer=kwargs.get("final_answer"),
            status=kwargs.get("status", TurnStatus.PROCESSING),
            created_at=datetime.now(UTC),
        )
        turns_db[t.turn_id] = t
        return t

    async def fake_get_turn(self, tid: uuid.UUID):
        return turns_db.get(tid)

    async def fake_get_turn_or_raise(self, tid: uuid.UUID):
        if tid not in turns_db:
            raise NotFoundError("Turn not found")
        return turns_db[tid]

    async def fake_get_by_id_and_thread(self, tid: uuid.UUID, th_id: uuid.UUID):
        t = turns_db.get(tid)
        return t if t and t.thread_id == th_id else None

    async def fake_update_turn(self, obj: InteractionTurn, **values):
        for k, v in values.items():
            setattr(obj, k, v)
        return obj

    async def fake_add_run(self, obj: InvestigationRun, *, flush: bool = True):
        if obj.run_id is None:
            obj.run_id = uuid.uuid4()
        obj.created_at = datetime.now(UTC)
        runs_db[obj.run_id] = obj
        return obj

    async def fake_get_run(self, rid: uuid.UUID):
        return runs_db.get(rid)

    async def fake_get_run_or_raise(self, rid: uuid.UUID):
        return runs_db[rid]

    async def fake_update_run(self, obj: InvestigationRun, **values):
        for k, v in values.items():
            setattr(obj, k, v)
        return obj

    monkeypatch.setattr(
        ConversationThreadRepository, "get_by_id_and_workspace", fake_get_thread
    )
    monkeypatch.setattr(ConversationThreadRepository, "touch", fake_touch_thread)
    monkeypatch.setattr(
        InteractionTurnRepository, "list_recent_completed_by_thread", fake_list_recent
    )
    monkeypatch.setattr(InteractionTurnRepository, "create", fake_create_turn)
    monkeypatch.setattr(InteractionTurnRepository, "get", fake_get_turn)
    monkeypatch.setattr(
        InteractionTurnRepository, "get_or_raise", fake_get_turn_or_raise
    )
    monkeypatch.setattr(
        InteractionTurnRepository, "get_by_id_and_thread", fake_get_by_id_and_thread
    )
    monkeypatch.setattr(InteractionTurnRepository, "update", fake_update_turn)
    monkeypatch.setattr(InvestigationRunRepository, "add", fake_add_run)
    monkeypatch.setattr(InvestigationRunRepository, "get", fake_get_run)
    monkeypatch.setattr(
        InvestigationRunRepository, "get_or_raise", fake_get_run_or_raise
    )
    monkeypatch.setattr(InvestigationRunRepository, "update", fake_update_run)

    # 1. Nhánh OUT_OF_SCOPE: chỉ 1 LLM call, không tạo InvestigationRun, status = OUT_OF_SCOPE
    llm_oos = FakeLLMGateway([FakeLLMGateway.answer("OUT_OF_SCOPE")])
    svc_oos = ConversationService(llm=llm_oos)
    events_oos = [
        ev async for ev in svc_oos.stream_turn(ws_id, thread_id, user_id, "Hôm nay trời mưa không?")
    ]
    assert [e["type"] for e in events_oos] == [
        "turn_started",
        "status",
        "intent_decided",
        "token",
        "final",
    ]
    assert events_oos[2]["intent"] == "OUT_OF_SCOPE"
    assert events_oos[-1]["run_id"] is None
    assert events_oos[-1]["turn"]["status"] == "OUT_OF_SCOPE"
    assert events_oos[-1]["turn"]["investigation_run_id"] is None
    assert len(llm_oos.calls) == 1
    assert len(runs_db) == 0

    # 2. Nhánh CHITCHAT: 2 LLM calls (Call 1 Gate + Call 2 Chitchat stream), không tạo Run, status = COMPLETED
    llm_chat = FakeLLMGateway(
        [
            FakeLLMGateway.answer("CHITCHAT"),
            FakeLLMGateway.answer("Xin chào chuyên viên, tôi có thể giúp gì?"),
        ]
    )
    svc_chat = ConversationService(llm=llm_chat)
    events_chat = [
        ev async for ev in svc_chat.stream_turn(ws_id, thread_id, user_id, "Xin chào bạn!")
    ]
    assert events_chat[2]["intent"] == "CHITCHAT"
    assert events_chat[-1]["run_id"] is None
    assert events_chat[-1]["turn"]["status"] == "COMPLETED"
    assert events_chat[-1]["turn"]["investigation_run_id"] is None
    assert "Xin chào chuyên viên" in events_chat[-1]["turn"]["final_answer"]
    assert len(llm_chat.calls) == 2
    assert llm_chat.calls[1]["params"]["enable_thinking"] is False
    assert llm_chat.calls[0]["params"]["trace_id"] == events_chat[0]["turn_id"]
    assert llm_chat.calls[1]["params"]["trace_id"] == events_chat[0]["turn_id"]
    assert llm_chat.calls[1]["params"]["name"] == "chitchat_call_2"
    assert len(runs_db) == 0

    # 3. Nhánh INVESTIGATE: Tạo InvestigationRun, chạy Bước 0, đồng bộ COMPLETED cho cả Turn và Run
    llm_inv = FakeLLMGateway(
        [
            FakeLLMGateway.answer("INVESTIGATE"),
            FakeLLMGateway.answer("Doanh thu và dòng tiền khả quan."),
        ]
    )
    svc_inv = ConversationService(llm=llm_inv)
    events_inv = [
        ev
        async for ev in svc_inv.stream_turn(
            ws_id, thread_id, user_id, "Phân tích dòng tiền khách hàng?"
        )
    ]
    event_types_inv = [e["type"] for e in events_inv]
    assert "run_started" in event_types_inv
    assert "step" in event_types_inv
    assert event_types_inv[-1] == "final"
    run_id_str = events_inv[-1]["run_id"]
    assert run_id_str is not None
    assert events_inv[-1]["turn"]["status"] == "COMPLETED"
    assert events_inv[-1]["turn"]["investigation_run_id"] == run_id_str
    run_obj = runs_db[uuid.UUID(run_id_str)]
    assert run_obj.status == RunStatus.COMPLETED
    assert run_obj.iteration_steps == 1
    assert run_obj.termination_reason == TerminationReason.ANSWERED_FROM_CONTEXT

    # 4. Kiểm thử cancel_turn chủ động khi Turn đang PROCESSING và đã có Run RUNNING
    active_turn = await fake_create_turn(
        None,
        thread_id=thread_id,
        user_id=user_id,
        user_query="Đang phân tích dở...",
        status=TurnStatus.PROCESSING,
    )
    active_run = await fake_add_run(
        None, InvestigationRun(status=RunStatus.RUNNING, model_name="qwen3")
    )
    active_turn.investigation_run_id = active_run.run_id

    canceled_out = await svc_inv.cancel_turn(ws_id, thread_id, active_turn.turn_id)
    assert canceled_out.status == TurnStatus.CANCELED
    assert "Đã dừng phản hồi" in (canceled_out.final_answer or "")
    assert active_run.status == RunStatus.CANCELED
    assert active_run.termination_reason == TerminationReason.USER_ABORTED
    assert active_run.completed_at is not None

    # 5. Kiểm thử hủy giữa chừng (asyncio.CancelledError) khi đang stream CHITCHAT (Run = None)
    import asyncio

    llm_chat_abort = FakeLLMGateway(
        [
            FakeLLMGateway.intent("CHITCHAT", logprob=-0.02),
            FakeLLMGateway.stream_chunks(
                ["Xin chào, ", "tôi đang hướng dẫn..."],
                cancel_after_chunk=1,
            ),
        ]
    )
    svc_chat_abort = ConversationService(llm=llm_chat_abort)
    aborted_events: list[dict] = []
    with pytest.raises(asyncio.CancelledError):
        async for ev in svc_chat_abort.stream_turn(
            ws_id, thread_id, user_id, "Hướng dẫn tôi cách dùng?"
        ):
            aborted_events.append(ev)

    started_tid = uuid.UUID(aborted_events[0]["turn_id"])
    aborted_turn_obj = turns_db[started_tid]
    assert aborted_turn_obj.status == TurnStatus.CANCELED
    assert aborted_turn_obj.investigation_run_id is None
    assert "Xin chào," in (aborted_turn_obj.final_answer or "")
    assert "Đã dừng phản hồi" in (aborted_turn_obj.final_answer or "")

    # 6. Kiểm thử đóng generator (aclose -> GeneratorExit) ngay sau first_event (turn_started)
    # để mô phỏng trường hợp client ngắt kết nối sớm hoặc StrictMode/Uvicorn hủy CancelScope.
    import anyio

    llm_early_close = FakeLLMGateway([FakeLLMGateway.answer("INVESTIGATE")])
    svc_early_close = ConversationService(llm=llm_early_close)
    gen = svc_early_close.stream_turn(
        ws_id, thread_id, user_id, "Công ty đang nợ bao nhiêu?"
    )
    first_ev = await anext(gen)
    early_tid = uuid.UUID(first_ev["turn_id"])
    assert turns_db[early_tid].status == TurnStatus.PROCESSING

    with anyio.CancelScope() as scope:
        scope.cancel()
        with anyio.CancelScope(shield=True):
            await gen.aclose()

    assert turns_db[early_tid].status == TurnStatus.CANCELED
    assert "Đã dừng phản hồi" in (turns_db[early_tid].final_answer or "")


@pytest.mark.asyncio
async def test_service_bookmark_and_feedback_uc08_uc09(monkeypatch: pytest.MonkeyPatch):
    session = AsyncMock()
    svc = ConversationService(session)

    ws_id = uuid.uuid4()
    thread_id = uuid.uuid4()
    turn_id = uuid.uuid4()
    user_id = uuid.uuid4()
    now = datetime.now(UTC)

    thread_obj = ConversationThread(
        thread_id=thread_id,
        workspace_id=ws_id,
        title="Thẩm định tín dụng",
        created_at=now,
        updated_at=now,
    )
    completed_turn = InteractionTurn(
        turn_id=turn_id,
        thread_id=thread_id,
        user_id=user_id,
        investigation_run_id=None,
        user_query="Doanh thu năm 2024?",
        final_answer="Doanh thu thuần đạt 150 tỷ đồng.",
        status=TurnStatus.COMPLETED,
        created_at=now,
    )

    svc.threads.get_by_id_and_workspace = AsyncMock(return_value=thread_obj)
    svc.turns.get_by_id_and_thread = AsyncMock(return_value=completed_turn)

    # 1. Kiểm tra chặn Bookmark / Feedback khi Turn chưa hoàn thành (PROCESSING, CANCELED, FAILED, RECEIVED)
    for invalid_status in (
        TurnStatus.RECEIVED,
        TurnStatus.PROCESSING,
        TurnStatus.CANCELED,
        TurnStatus.FAILED,
    ):
        incomplete_turn = InteractionTurn(
            turn_id=turn_id,
            thread_id=thread_id,
            user_id=user_id,
            user_query="Đang chạy...",
            status=invalid_status,
            created_at=now,
        )
        svc.turns.get_by_id_and_thread = AsyncMock(return_value=incomplete_turn)
        with pytest.raises(BadRequestError):
            await svc.upsert_bookmark(
                ws_id, thread_id, turn_id, user_id, BookmarkCreate(note="Ghi chú")
            )
        with pytest.raises(BadRequestError):
            await svc.upsert_feedback(
                ws_id,
                thread_id,
                turn_id,
                user_id,
                FeedbackCreate(rating=RatingEnum.GOOD),
            )

    # Khôi phục turn COMPLETED
    svc.turns.get_by_id_and_thread = AsyncMock(return_value=completed_turn)

    # 2. UC-08: Upsert & Delete Bookmark (chuẩn hóa khoảng trắng note)
    bm_id = uuid.uuid4()

    async def fake_upsert_bm(uid, tid, note):
        return Bookmark(
            bookmark_id=bm_id,
            user_id=uid,
            turn_id=tid,
            note=note,
            created_at=now,
        )

    svc.bookmarks.upsert_for_user_and_turn = AsyncMock(side_effect=fake_upsert_bm)
    bm_out = await svc.upsert_bookmark(
        ws_id, thread_id, turn_id, user_id, BookmarkCreate(note="  Cần đối chiếu BCTC  ")
    )
    assert bm_out.bookmark_id == bm_id
    assert bm_out.note == "Cần đối chiếu BCTC"

    bm_out_empty = await svc.upsert_bookmark(
        ws_id, thread_id, turn_id, user_id, BookmarkCreate(note="   ")
    )
    assert bm_out_empty.note is None

    existing_bm = Bookmark(
        bookmark_id=bm_id, user_id=user_id, turn_id=turn_id, note="Note", created_at=now
    )
    svc.bookmarks.get_for = AsyncMock(return_value=existing_bm)
    svc.bookmarks.delete = AsyncMock()
    await svc.delete_bookmark(ws_id, thread_id, turn_id, user_id)
    svc.bookmarks.delete.assert_awaited_once_with(existing_bm)

    # 3. UC-09: Upsert Feedback - Chặn BAD không có reasons
    with pytest.raises(BadRequestError):
        await svc.upsert_feedback(
            ws_id,
            thread_id,
            turn_id,
            user_id,
            FeedbackCreate(rating=RatingEnum.BAD, reasons=[]),
        )

    # 4. UC-09: Upsert Feedback GOOD & BAD kèm ghi điểm Langfuse Telemetry
    fb_id = uuid.uuid4()

    async def fake_upsert_fb(uid, tid, *, rating, reasons, comment):
        return Feedback(
            feedback_id=fb_id,
            user_id=uid,
            turn_id=tid,
            rating=rating,
            reasons=reasons,
            comment=comment,
            created_at=now,
        )

    svc.feedbacks.upsert_for_user_and_turn = AsyncMock(side_effect=fake_upsert_fb)

    recorded_scores: list[dict] = []

    class DummyTelemetry:
        def score(self, trace_id: str, name: str, value: float, comment: str | None = None):
            recorded_scores.append(
                {
                    "trace_id": trace_id,
                    "name": name,
                    "value": value,
                    "comment": comment,
                }
            )

    monkeypatch.setattr(
        "app.modules.conversation.services.conversation_service.get_telemetry",
        lambda: DummyTelemetry(),
    )

    fb_good = await svc.upsert_feedback(
        ws_id,
        thread_id,
        turn_id,
        user_id,
        FeedbackCreate(rating=RatingEnum.GOOD, reasons=[]),
    )
    assert fb_good.rating == RatingEnum.GOOD
    assert fb_good.reasons == []
    assert recorded_scores[-1] == {
        "trace_id": str(turn_id),
        "name": "analyst_feedback",
        "value": 1.0,
        "comment": None,
    }

    fb_bad = await svc.upsert_feedback(
        ws_id,
        thread_id,
        turn_id,
        user_id,
        FeedbackCreate(
            rating=RatingEnum.BAD,
            reasons=[
                FeedbackReason.WRONG_CITATION,
                FeedbackReason.CALCULATION_ERROR,
                FeedbackReason.WRONG_CITATION,  # duplicate -> deduplicated preserving order
            ],
            comment="  Sai số liệu cột năm 2024  ",
        ),
    )
    assert fb_bad.rating == RatingEnum.BAD
    assert fb_bad.reasons == [
        FeedbackReason.WRONG_CITATION,
        FeedbackReason.CALCULATION_ERROR,
    ]
    assert fb_bad.comment == "Sai số liệu cột năm 2024"
    assert recorded_scores[-1] == {
        "trace_id": str(turn_id),
        "name": "analyst_feedback",
        "value": 0.0,
        "comment": "[WRONG_CITATION, CALCULATION_ERROR] Sai số liệu cột năm 2024",
    }

    # 5. get_thread_detail đính kèm bookmark & feedback theo user_id
    svc.turns.list_by_thread = AsyncMock(return_value=[completed_turn])
    svc.bookmarks.map_by_turn_ids_for_user = AsyncMock(
        return_value={turn_id: existing_bm}
    )
    svc.feedbacks.map_by_turn_ids_for_user = AsyncMock(
        return_value={
            turn_id: Feedback(
                feedback_id=fb_id,
                user_id=user_id,
                turn_id=turn_id,
                rating=RatingEnum.GOOD,
                reasons=[],
                comment=None,
                created_at=now,
            )
        }
    )
    detail = await svc.get_thread_detail(ws_id, thread_id, user_id=user_id)
    assert len(detail.turns) == 1
    assert detail.turns[0].bookmark is not None
    assert detail.turns[0].bookmark.bookmark_id == bm_id
    assert detail.turns[0].feedback is not None
    assert detail.turns[0].feedback.rating == RatingEnum.GOOD

    # 6. UC-09: Delete Feedback
    existing_fb = Feedback(
        feedback_id=fb_id,
        user_id=user_id,
        turn_id=turn_id,
        rating=RatingEnum.GOOD,
        reasons=[],
        comment=None,
        created_at=now,
    )
    svc.feedbacks.get_for = AsyncMock(return_value=existing_fb)
    svc.feedbacks.delete = AsyncMock()
    await svc.delete_feedback(ws_id, thread_id, turn_id, user_id)
    svc.feedbacks.delete.assert_awaited_once_with(existing_fb)

    # 7. Cho phép Bookmark / Feedback trên lượt hỏi đáp có status == OUT_OF_SCOPE
    oos_turn = InteractionTurn(
        turn_id=turn_id,
        thread_id=thread_id,
        user_id=user_id,
        user_query="Câu hỏi ngoài phạm vi?",
        final_answer="Xin lỗi, ngoài phạm vi.",
        status=TurnStatus.OUT_OF_SCOPE,
        created_at=now,
    )
    svc.turns.get_by_id_and_thread = AsyncMock(return_value=oos_turn)
    bm_oos = await svc.upsert_bookmark(
        ws_id, thread_id, turn_id, user_id, BookmarkCreate(note="Lưu OOS")
    )
    assert bm_oos.note == "Lưu OOS"
    fb_oos = await svc.upsert_feedback(
        ws_id,
        thread_id,
        turn_id,
        user_id,
        FeedbackCreate(rating=RatingEnum.GOOD, comment="Phân loại chuẩn"),
    )
    assert fb_oos.rating == RatingEnum.GOOD

    # 8. Chống IDOR: thread không thuộc workspace hoặc turn không thuộc thread -> NotFoundError
    svc.turns.get_by_id_and_thread = AsyncMock(return_value=None)
    with pytest.raises(NotFoundError):
        await svc.upsert_bookmark(ws_id, thread_id, uuid.uuid4(), user_id, BookmarkCreate())
    with pytest.raises(NotFoundError):
        await svc.delete_bookmark(ws_id, thread_id, uuid.uuid4(), user_id)
    with pytest.raises(NotFoundError):
        await svc.upsert_feedback(
            ws_id, thread_id, uuid.uuid4(), user_id, FeedbackCreate(rating=RatingEnum.GOOD)
        )
    with pytest.raises(NotFoundError):
        await svc.delete_feedback(ws_id, thread_id, uuid.uuid4(), user_id)

    svc.threads.get_by_id_and_workspace = AsyncMock(return_value=None)
    with pytest.raises(NotFoundError):
        await svc.upsert_bookmark(ws_id, uuid.uuid4(), turn_id, user_id, BookmarkCreate())
    with pytest.raises(NotFoundError):
        await svc.delete_feedback(ws_id, uuid.uuid4(), turn_id, user_id)


