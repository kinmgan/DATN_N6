"""Điều kiện được "Chạy tiếp" một lượt điều tra (AI-03). Dùng chung cho API và `TurnOut.can_resume`."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import RunStatus, TurnStatus
from app.modules.conversation.models import InteractionTurn
from app.modules.conversation.repositories.conversation_repository import InteractionTurnRepository
from app.modules.investigation.agent.checkpoint import has_checkpoints
from app.modules.investigation.agent.run_lock import is_run_locked
from app.modules.investigation.repositories.investigation_repository import (
    InvestigationRunRepository,
)

_RESUMABLE_STATUSES = (TurnStatus.CANCELED, TurnStatus.FAILED, TurnStatus.PROCESSING)

NOT_RESUMABLE = "Lượt hỏi này không ở trạng thái có thể chạy tiếp."
NOT_OWNER = "Chỉ người đặt câu hỏi mới được chạy tiếp lượt này."
NOT_LATEST = "Chỉ chạy tiếp được lượt hỏi cuối cùng của cuộc trò chuyện."
FROM_APPRAISAL = "Lượt sinh trang thẩm định không hỗ trợ chạy tiếp từ chat."
FROM_OVERVIEW = "Lượt sinh trang Tổng quan không hỗ trợ chạy tiếp."
EXPIRED = "Phiên điều tra đã hết hạn lưu, vui lòng đặt lại câu hỏi."
STILL_RUNNING = "Lượt hỏi đang được xử lý."


async def resume_block_reason(
    session: AsyncSession,
    turn: InteractionTurn,
    *,
    user_id: uuid.UUID,
    check_lock: bool = True,
) -> str | None:
    """Trả `None` nếu được chạy tiếp, ngược lại là lý do từ chối.

    `check_lock=False` khi người gọi đang tự giữ khoá của run.
    """
    run_id = turn.investigation_run_id
    if run_id is None or turn.status not in _RESUMABLE_STATUSES:
        return NOT_RESUMABLE
    if turn.user_id != user_id:
        return NOT_OWNER

    turns = InteractionTurnRepository(session)
    if await turns.get_latest_turn_id(turn.thread_id) != turn.turn_id:
        return NOT_LATEST
    if await turns.is_appraisal_thread(turn.thread_id):
        return FROM_APPRAISAL
    if await turns.is_overview_thread(turn.thread_id):
        return FROM_OVERVIEW

    run = await InvestigationRunRepository(session).get(run_id)
    if run is None or run.status == RunStatus.COMPLETED:
        return NOT_RESUMABLE
    if run_id not in await has_checkpoints([run_id]):
        return EXPIRED
    # CANCELED / FAILED không xét khoá: luồng cũ có thể chưa kịp đóng, endpoint sẽ chặn bằng khoá
    if check_lock and turn.status == TurnStatus.PROCESSING and await is_run_locked(run_id):
        return STILL_RUNNING
    return None
