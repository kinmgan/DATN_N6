"""Read-only repository thống kê Feedback chất lượng AI cho Admin Portal."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import RatingEnum
from app.modules.conversation.models.feedback import Feedback
from app.modules.conversation.models.interaction_turn import InteractionTurn
from app.modules.identity.models.user import User


class FeedbackAuditRepository:
    """Truy vấn chỉ đọc (READ-ONLY) trên bảng `feedbacks` phục vụ Admin Dashboard."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def count_by_rating(self) -> dict[str, int]:
        """Đếm số lượng feedback theo rating (GOOD / BAD)."""
        stmt = select(Feedback.rating, func.count(Feedback.feedback_id).label("cnt")).group_by(Feedback.rating)
        rows = (await self.session.execute(stmt)).all()
        counts: dict[str, int] = {}
        for row in rows:
            key = row.rating.value if hasattr(row.rating, "value") else str(row.rating)
            counts[key] = int(row.cnt)
        return counts

    async def count_by_reason(self) -> list[tuple[str, int]]:
        """Thống kê số lần xuất hiện của từng mã lỗi (unnest mảng `reasons`), sắp xếp giảm dần."""
        reason_col = func.unnest(Feedback.reasons).label("reason")
        stmt = (
            select(reason_col, func.count().label("cnt"))
            .where(Feedback.rating == RatingEnum.BAD)
            .group_by(reason_col)
            .order_by(func.count().desc(), reason_col.asc())
        )
        rows = (await self.session.execute(stmt)).all()
        result: list[tuple[str, int]] = []
        for row in rows:
            code = row.reason.value if hasattr(row.reason, "value") else str(row.reason)
            result.append((code, int(row.cnt)))
        return result

    async def list_recent_bad(self, *, limit: int = 5) -> list[Any]:
        """Lấy danh sách đánh giá BAD gần nhất kèm username và câu hỏi gốc."""
        stmt = (
            select(
                Feedback.feedback_id,
                Feedback.reasons,
                Feedback.comment,
                Feedback.created_at,
                User.username,
                InteractionTurn.user_query,
            )
            .join(User, Feedback.user_id == User.user_id)
            .join(InteractionTurn, Feedback.turn_id == InteractionTurn.turn_id)
            .where(Feedback.rating == RatingEnum.BAD)
            .order_by(Feedback.created_at.desc())
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).all())
