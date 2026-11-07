"""Unit tests cho module conversation (DTOs, mock reply, service logic)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.core.enums import TurnStatus
from app.core.exceptions import BadRequestError, NotFoundError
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
