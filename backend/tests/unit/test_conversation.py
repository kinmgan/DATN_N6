"""Unit tests cho module conversation (DTOs, mock reply, service logic)."""

from __future__ import annotations

import math
import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.core.config import get_settings
from app.core.enums import TurnStatus
from app.core.exceptions import BadRequestError, NotFoundError
from app.infrastructure.llm_gateway.client import OpenAICompatLLMGateway
from app.infrastructure.observability.telemetry import get_telemetry
from app.modules.conversation.dtos.conversation import (
    ThreadCreate,
    ThreadDetailOut,
    TurnCreate,
)
from app.modules.conversation.models import ConversationThread, InteractionTurn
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

    # 3. Nhánh CHITCHAT khi provider không trả logprobs (logprobs=None) -> Mặc định confidence = 1.0 -> giữ CHITCHAT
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
