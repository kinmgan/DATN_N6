"""Unit tests cho phân hệ InvestigationRun (Bước 0 / Thinking 0), SharedPrefixPrompt & đồng bộ InteractionTurn."""

from __future__ import annotations

import asyncio
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from app.core.enums import RunStatus, TerminationReason, TurnStatus
from app.core.exceptions import NotFoundError
from app.modules.conversation.models import ConversationThread, InteractionTurn
from app.modules.conversation.repositories.conversation_repository import (
    ConversationThreadRepository,
    InteractionTurnRepository,
)
from app.modules.conversation.services.conversation_service import ConversationService
from app.modules.investigation.agent.interrupted import LLM_INTERRUPTED_NOTICE
from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.prompts import (
    INTENT_GATE_SUFFIX_PROMPT,
    SYSTEM_PROMPT,
    build_intent_gate_messages,
    build_shared_prefix_messages,
)
from app.modules.investigation.agent.state import AgentState
from app.modules.investigation.models import InvestigationRun
from app.modules.investigation.repositories.investigation_repository import (
    InvestigationRunRepository,
)
from app.modules.investigation.services.investigation_service import (
    CANCELED_ANSWER_SUFFIX,
    InvestigationService,
)
from tests.fakes.llm import FakeLLMGateway

HANDBOOK_INDEX = "### [MỤC LỤC CẨM NANG NGHIỆP VỤ (đọc bằng công cụ read_handbook)]\n  M04 §2.1 Hạn mức"


def test_shared_prefix_prompt_exact_match_and_immutability():
    """Kịch bản 1: Kiểm thử SharedPrefixPrompt giữa Call 1 (Intent Gate) và Call 2 (Agent Loop Bước 0)."""
    thread_id = uuid.uuid4()
    user_id = uuid.uuid4()

    history_turns = [
        InteractionTurn(
            turn_id=uuid.uuid4(),
            thread_id=thread_id,
            user_id=user_id,
            user_query="Doanh thu thuần năm 2024 của công ty là bao nhiêu?",
            final_answer="Doanh thu thuần năm 2024 đạt 450 tỷ đồng, tăng 12% so với 2023.",
            status=TurnStatus.COMPLETED,
        ),
        # Lượt bị hủy hoặc ngoài phạm vi không được đưa vào prefix lịch sử chuẩn
        InteractionTurn(
            turn_id=uuid.uuid4(),
            thread_id=thread_id,
            user_id=user_id,
            user_query="Câu hỏi bị hủy giữa chừng",
            final_answer="*(Đã dừng phản hồi theo yêu cầu)*",
            status=TurnStatus.CANCELED,
        ),
        InteractionTurn(
            turn_id=uuid.uuid4(),
            thread_id=thread_id,
            user_id=user_id,
            user_query="Thời tiết hôm nay?",
            final_answer="Ngoài phạm vi",
            status=TurnStatus.OUT_OF_SCOPE,
        ),
        InteractionTurn(
            turn_id=uuid.uuid4(),
            thread_id=thread_id,
            user_id=user_id,
            user_query="Hệ số khả năng thanh toán hiện hành năm 2024 thế nào?",
            final_answer="Hệ số thanh toán hiện hành đạt 1.65 lần, ở mức an toàn.",
            status=TurnStatus.COMPLETED,
        ),
    ]

    current_query = "Đánh giá rủi ro dòng tiền trả nợ ngắn hạn từ các chỉ số trên?"
    base_messages = build_shared_prefix_messages(
        SYSTEM_PROMPT, history_turns, current_query
    )
    snapshot_before = [dict(m) for m in base_messages]

    # Cấu trúc base_messages: 1 system + 2*2 history (chỉ lấy COMPLETED) + 1 current user = 6 messages
    assert len(base_messages) == 6
    assert base_messages[0] == {"role": "system", "content": SYSTEM_PROMPT}
    assert base_messages[1] == {
        "role": "user",
        "content": "Doanh thu thuần năm 2024 của công ty là bao nhiêu?",
    }
    assert base_messages[2] == {
        "role": "assistant",
        "content": "Doanh thu thuần năm 2024 đạt 450 tỷ đồng, tăng 12% so với 2023.",
    }
    assert base_messages[3] == {
        "role": "user",
        "content": "Hệ số khả năng thanh toán hiện hành năm 2024 thế nào?",
    }
    assert base_messages[4] == {
        "role": "assistant",
        "content": "Hệ số thanh toán hiện hành đạt 1.65 lần, ở mức an toàn.",
    }
    assert base_messages[5] == {"role": "user", "content": current_query}

    # Tạo message cho Call 1 (Intent Gate)
    gate_messages = build_intent_gate_messages(base_messages)
    assert len(gate_messages) == len(base_messages) + 1

    # Xác nhận phần tử 0..len(base_messages)-1 của Call 1 và Call 2 giống hệt nhau từng ký tự
    for idx in range(len(base_messages)):
        assert gate_messages[idx]["role"] == base_messages[idx]["role"]
        assert gate_messages[idx]["content"] == base_messages[idx]["content"]
        assert gate_messages[idx] == base_messages[idx]

    assert gate_messages[: len(base_messages)] == base_messages
    assert gate_messages[-1] == {
        "role": "user",
        "content": INTENT_GATE_SUFFIX_PROMPT,
    }

    # Đảm bảo base_messages gốc không bị mutate
    assert base_messages == snapshot_before
    gate_messages[0]["content"] = "mutated"
    assert base_messages[0]["content"] == SYSTEM_PROMPT


@pytest.mark.asyncio
async def test_agent_loop_step0_stream_and_limits():
    """Kiểm thử trực tiếp AgentLoop.run(state) ở Bước 0 và các chốt chặn giới hạn an toàn."""
    run_id = uuid.uuid4()
    ws_id = uuid.uuid4()
    query = "Phân tích cấu trúc nợ vay ngắn hạn của doanh nghiệp?"
    base_messages = build_shared_prefix_messages(SYSTEM_PROMPT, [], query)

    chunks = [
        "Bước 0: ",
        "Cần rà soát tỷ trọng nợ ngắn hạn trên tổng nợ phải trả, ",
        "vòng quay vốn lưu động và dòng tiền thuần từ hoạt động kinh doanh.",
    ]
    fake_llm = FakeLLMGateway([FakeLLMGateway.stream_chunks(chunks, cached_tokens=96)])

    state = AgentState.new(
        run_id,
        ws_id,
        query,
        max_steps=8,
        timeout_s=60,
        base_messages=base_messages,
    )
    events = [ev async for ev in AgentLoop(fake_llm).run(state)]

    assert events[0] == {
        "type": "step",
        "step": 0,
        "phase": "thinking_step_0",
        "message": "Bước 1: Đang suy luận và phân tích yêu cầu với mô hình AI...",
    }
    token_events = [e for e in events if e["type"] == "token"]
    assert [e["delta"] for e in token_events] == chunks
    assert state.step == 1
    assert state.final_answer == "".join(chunks).strip()
    assert state.termination == TerminationReason.ANSWERED_FROM_CONTEXT
    assert state.ttft_ms is not None and state.ttft_ms >= 0.0
    assert len(fake_llm.calls) == 1
    assert fake_llm.calls[0]["method"] == "stream"
    assert fake_llm.calls[0]["messages"] == base_messages
    assert "enable_thinking" not in fake_llm.calls[0]["params"]  # SEC-09: theo settings.llm_enable_thinking

    # Kiểm thử chạm giới hạn max_steps = 0 -> dừng ngay với MAX_STEPS_EXCEEDED
    state_max = AgentState.new(run_id, ws_id, query, max_steps=0, timeout_s=60)
    events_max = [ev async for ev in AgentLoop(fake_llm).run(state_max)]
    assert events_max == []
    assert state_max.termination == TerminationReason.MAX_STEPS_EXCEEDED

    # Kiểm thử chạm giới hạn timeout_s = -1 -> dừng ngay với TIMEOUT
    state_timeout = AgentState.new(run_id, ws_id, query, max_steps=8, timeout_s=-1)
    events_timeout = [ev async for ev in AgentLoop(fake_llm).run(state_timeout)]
    assert events_timeout == []
    assert state_timeout.termination == TerminationReason.TIMEOUT


def _install_in_memory_repos(monkeypatch: pytest.MonkeyPatch):
    """Helper cài đặt in-memory store cho Thread, Turn, Run phục vụ unit test vòng đời DB."""
    ws_id = uuid.uuid4()
    thread_id = uuid.uuid4()
    user_id = uuid.uuid4()
    now = datetime.now(UTC)

    thread_store = ConversationThread(
        thread_id=thread_id,
        workspace_id=ws_id,
        title="Thẩm định hồ sơ tín dụng",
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
        if rid not in runs_db:
            raise NotFoundError("Run not found")
        return runs_db[rid]

    async def fake_update_run(self, obj: InvestigationRun, **values):
        for k, v in values.items():
            setattr(obj, k, v)
        return obj

    monkeypatch.setattr(
        ConversationThreadRepository, "get_by_id_and_workspace", fake_get_thread
    )
    monkeypatch.setattr(ConversationThreadRepository, "touch", fake_touch_thread)

    async def fake_handbook_index(self):
        return HANDBOOK_INDEX

    monkeypatch.setattr(InvestigationService, "load_handbook_index", fake_handbook_index)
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

    return ws_id, thread_id, user_id, turns_db, runs_db


@pytest.mark.asyncio
async def test_investigate_step0_success_lifecycle(monkeypatch: pytest.MonkeyPatch):
    """Kịch bản 2: Kiểm thử luồng INVESTIGATE Bước 0 thành công (Call 1 + Call 2, SharedPrefix & DB state)."""
    ws_id, thread_id, user_id, turns_db, runs_db = _install_in_memory_repos(monkeypatch)

    # Thêm 1 lượt hội thoại đã hoàn tất trước đó để kiểm tra SharedPrefix có lịch sử
    prev_turn = InteractionTurn(
        turn_id=uuid.uuid4(),
        thread_id=thread_id,
        user_id=user_id,
        user_query="Doanh nghiệp vay bao nhiêu?",
        final_answer="Doanh nghiệp đề xuất hạn mức 50 tỷ đồng.",
        status=TurnStatus.COMPLETED,
        created_at=datetime.now(UTC),
    )
    turns_db[prev_turn.turn_id] = prev_turn

    step0_chunks = [
        "1. Phân tích khả năng trả nợ: ",
        "Cần đối chiếu dòng tiền thuần từ hoạt động kinh doanh với nghĩa vụ nợ đến hạn.\n",
        "2. Rủi ro trọng yếu: ",
        "Kiểm tra lịch sử nhóm nợ CIC và biến động doanh thu trên T24.",
    ]
    expected_answer = "".join(step0_chunks).strip()

    fake_llm = FakeLLMGateway(
        [
            FakeLLMGateway.intent("INVESTIGATE", logprob=-0.01, cached_tokens=64),
            FakeLLMGateway.stream_chunks(step0_chunks, cached_tokens=128),
        ]
    )

    svc = ConversationService(llm=fake_llm)
    query = "Phân tích khả năng trả nợ và các rủi ro trọng yếu của khoản vay 50 tỷ?"

    collected_events: list[dict] = []
    observed_running_status: RunStatus | None = None

    async for ev in svc.stream_turn(ws_id, thread_id, user_id, query):
        collected_events.append(ev)
        if ev["type"] == "run_started":
            rid = uuid.UUID(ev["run_id"])
            # Ngay khi run_started phát ra, Run phải đang RUNNING và đã gắn vào Turn
            observed_running_status = runs_db[rid].status
            turn_id_current = uuid.UUID(collected_events[0]["turn_id"])
            assert turns_db[turn_id_current].investigation_run_id == rid

    assert observed_running_status == RunStatus.RUNNING

    # 1. Xác nhận thứ tự sự kiện SSE
    event_types = [e["type"] for e in collected_events]
    assert event_types[:5] == [
        "turn_started",
        "status",
        "intent_decided",
        "run_started",
        "step",
    ]
    assert event_types[-1] == "final"
    assert [e["delta"] for e in collected_events if e["type"] == "token"] == [expected_answer]

    # 2. Xác nhận SharedPrefixPrompt giữa Call 1 (IntentGate) và Call 2 (AgentLoop Bước 0)
    assert len(fake_llm.calls) == 2
    call1_msgs = fake_llm.calls[0]["messages"]
    call2_msgs = fake_llm.calls[1]["messages"]
    assert len(call1_msgs) == len(call2_msgs) + 1
    # System + lịch sử giống hệt; mục lục cẩm nang chỉ nối SAU câu hỏi ở Call 2 nên tiền tố vẫn dùng chung
    assert call1_msgs[: len(call2_msgs) - 1] == call2_msgs[:-1]
    question = call1_msgs[len(call2_msgs) - 1]["content"]
    assert call2_msgs[-1]["content"] == f"{question}\n\n{HANDBOOK_INDEX}"
    assert fake_llm.calls[0]["params"]["enable_thinking"] is False
    assert "enable_thinking" not in fake_llm.calls[1]["params"]  # SEC-09: theo settings.llm_enable_thinking
    assert fake_llm.calls[1]["method"] == "chat"
    assert len(fake_llm.calls[1]["tools"]) == 7

    # 3. Xác nhận trạng thái DB và Langfuse trace_id sau khi hoàn tất Bước 0
    final_ev = collected_events[-1]
    turn_id = uuid.UUID(collected_events[0]["turn_id"])
    run_id = uuid.UUID(final_ev["run_id"])

    assert fake_llm.calls[0]["params"]["trace_id"] == str(turn_id)
    assert fake_llm.calls[0]["params"]["name"] == "intent_gate_call_1"
    assert fake_llm.calls[0]["params"].get("parent_observation_id") is not None
    assert fake_llm.calls[1]["params"]["trace_id"] == str(turn_id)
    assert fake_llm.calls[1]["params"]["name"] == "agent_step_0"
    assert fake_llm.calls[1]["params"].get("parent_observation_id") is not None

    turn_record = turns_db[turn_id]
    run_record = runs_db[run_id]

    assert turn_record.investigation_run_id == run_id
    assert turn_record.status == TurnStatus.COMPLETED
    assert turn_record.final_answer == expected_answer

    assert run_record.status == RunStatus.COMPLETED
    assert run_record.iteration_steps == 1
    assert run_record.termination_reason in {
        TerminationReason.GOAL_REACHED,
        TerminationReason.ANSWERED_FROM_CONTEXT,
    }
    assert run_record.termination_reason == TerminationReason.ANSWERED_FROM_CONTEXT
    assert run_record.completed_at is not None


@pytest.mark.asyncio
async def test_investigate_step0_cancel_and_fail_synchronization(
    monkeypatch: pytest.MonkeyPatch,
):
    """Kịch bản 3: Kiểm thử Hủy (Cancel) và Lỗi (Fail) khi đang chạy InvestigationRun."""
    ws_id, thread_id, user_id, turns_db, runs_db = _install_in_memory_repos(monkeypatch)

    # --- 3A. Hủy giữa chừng (asyncio.CancelledError) khi InvestigationRun đang RUNNING ---
    fake_llm_cancel = FakeLLMGateway(
        [
            FakeLLMGateway.intent("INVESTIGATE", logprob=-0.02),
            FakeLLMGateway.stream_chunks(
                ["Bước 0: Đang phân tích dòng tiền...", "Phần này chưa kịp gửi"],
                cancel_after_chunk=1,
            ),
        ]
    )
    svc_cancel = ConversationService(llm=fake_llm_cancel)

    events_before_cancel: list[dict] = []
    status_while_running: RunStatus | None = None

    with pytest.raises(asyncio.CancelledError):
        async for ev in svc_cancel.stream_turn(
            ws_id, thread_id, user_id, "Đánh giá dòng tiền trả nợ?"
        ):
            events_before_cancel.append(ev)
            if ev["type"] == "run_started":
                status_while_running = runs_db[uuid.UUID(ev["run_id"])].status

    assert status_while_running == RunStatus.RUNNING
    assert any(e["type"] == "step" for e in events_before_cancel)

    canceled_turn_id = uuid.UUID(events_before_cancel[0]["turn_id"])
    canceled_turn = turns_db[canceled_turn_id]
    assert canceled_turn.investigation_run_id is not None
    canceled_run = runs_db[canceled_turn.investigation_run_id]

    # Xác nhận cả hai bảng đều chuyển trạng thái đồng bộ sang CANCELED / USER_ABORTED
    assert canceled_turn.status == TurnStatus.CANCELED
    assert CANCELED_ANSWER_SUFFIX in (canceled_turn.final_answer or "")
    assert canceled_run.status == RunStatus.CANCELED
    assert canceled_run.termination_reason == TerminationReason.USER_ABORTED
    assert canceled_run.completed_at is not None

    # --- 3B. Lỗi bất ngờ từ LLM trong lúc đang chạy InvestigationRun Bước 0 ---
    turn_for_fail = InteractionTurn(
        turn_id=uuid.uuid4(),
        thread_id=thread_id,
        user_id=user_id,
        user_query="Kiểm tra CIC khách hàng?",
        status=TurnStatus.PROCESSING,
        created_at=datetime.now(UTC),
    )
    turns_db[turn_for_fail.turn_id] = turn_for_fail

    fake_llm_fail = FakeLLMGateway(
        [
            FakeLLMGateway.stream_chunks(
                ["Đang kết nối..."],
                error_after_chunk=RuntimeError("LLM connection lost"),
            )
        ]
    )
    inv_service = InvestigationService(llm=fake_llm_fail)
    base_msgs = build_shared_prefix_messages(
        SYSTEM_PROMPT, [], turn_for_fail.user_query
    )
    fail_events = [
        ev
        async for ev in inv_service.execute_step0_for_turn(
            turn_id=turn_for_fail.turn_id,
            workspace_id=ws_id,
            query=turn_for_fail.user_query,
            base_messages=base_msgs,
        )
    ]

    assert fail_events[0]["type"] == "run_started"
    assert fail_events[-1]["type"] == "error"
    failed_run_id = uuid.UUID(fail_events[0]["run_id"])
    failed_run = runs_db[failed_run_id]

    assert turn_for_fail.status == TurnStatus.FAILED
    assert LLM_INTERRUPTED_NOTICE in (turn_for_fail.final_answer or "")
    assert fail_events[-1]["message"] == "Mô hình AI tạm gián đoạn, vui lòng thử lại"
    assert failed_run.status == RunStatus.FAILED
    assert failed_run.termination_reason == TerminationReason.SYSTEM_CRASH
    assert failed_run.completed_at is not None
