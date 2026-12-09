"""Read-only repository thống kê Feedback chất lượng AI cho Admin Portal."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import RatingEnum
from app.modules.conversation.models.feedback import Feedback
from app.modules.conversation.models.interaction_turn import InteractionTurn
from app.modules.identity.models.user import User


class FeedbackAuditRepository:
    """Truy vấn chỉ đọc (READ-ONLY) trên bảng `feedbacks` phục vụ Admin Dashboard."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    @staticmethod
    def _range(since: datetime | None, until: datetime | None) -> list[ColumnElement[bool]]:
        conds: list[ColumnElement[bool]] = []
        if since is not None:
            conds.append(Feedback.created_at >= since)
        if until is not None:
            conds.append(Feedback.created_at <= until)
        return conds

    async def count_by_rating(
        self, since: datetime | None = None, until: datetime | None = None
    ) -> dict[str, int]:
        """Đếm số lượng feedback theo rating (GOOD / BAD)."""
        stmt = (
            select(Feedback.rating, func.count(Feedback.feedback_id).label("cnt"))
            .where(*self._range(since, until))
            .group_by(Feedback.rating)
        )
        rows = (await self.session.execute(stmt)).all()
        counts: dict[str, int] = {}
        for row in rows:
            key = row.rating.value if hasattr(row.rating, "value") else str(row.rating)
            counts[key] = int(row.cnt)
        return counts

    async def count_by_reason(
        self, since: datetime | None = None, until: datetime | None = None
    ) -> list[tuple[str, int]]:
        """Thống kê số lần xuất hiện của từng mã lỗi (unnest mảng `reasons`), sắp xếp giảm dần."""
        reason_col = func.unnest(Feedback.reasons).label("reason")
        stmt = (
            select(reason_col, func.count().label("cnt"))
            .where(Feedback.rating == RatingEnum.BAD, *self._range(since, until))
            .group_by(reason_col)
            .order_by(func.count().desc(), reason_col.asc())
        )
        rows = (await self.session.execute(stmt)).all()
        result: list[tuple[str, int]] = []
        for row in rows:
            code = row.reason.value if hasattr(row.reason, "value") else str(row.reason)
            result.append((code, int(row.cnt)))
        return result

    async def list_recent_bad(
        self, *, limit: int = 5, since: datetime | None = None, until: datetime | None = None
    ) -> list[Any]:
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
            .where(Feedback.rating == RatingEnum.BAD, *self._range(since, until))
            .order_by(Feedback.created_at.desc())
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).all())

    async def trend(self, since: datetime, until: datetime, bucket: str) -> list[Any]:
        """Số đánh giá GOOD / BAD theo bucket thời gian (UTC)."""
        bucket_col = func.date_trunc(bucket, func.timezone("UTC", Feedback.created_at)).label("bucket_start")
        stmt = (
            select(
                bucket_col,
                func.count().filter(Feedback.rating == RatingEnum.GOOD).label("good"),
                func.count().filter(Feedback.rating == RatingEnum.BAD).label("bad"),
            )
            .where(*self._range(since, until))
            .group_by(bucket_col)
            .order_by(bucket_col)
        )
        return list((await self.session.execute(stmt)).all())

    async def list_paged(
        self,
        *,
        rating: RatingEnum | None,
        since: datetime | None,
        until: datetime | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Any], int]:
        conds = self._range(since, until)
        if rating is not None:
            conds.append(Feedback.rating == rating)
        total = (
            await self.session.execute(select(func.count()).select_from(Feedback).where(*conds))
        ).scalar_one()
        stmt = (
            select(
                Feedback.feedback_id,
                Feedback.turn_id,
                Feedback.rating,
                Feedback.reasons,
                Feedback.comment,
                Feedback.created_at,
                User.username,
                InteractionTurn.user_query,
                InteractionTurn.investigation_run_id,
            )
            .join(User, Feedback.user_id == User.user_id)
            .join(InteractionTurn, Feedback.turn_id == InteractionTurn.turn_id)
            .where(*conds)
            .order_by(Feedback.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).all()), int(total)
