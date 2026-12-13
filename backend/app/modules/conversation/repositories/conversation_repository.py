from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import func, select, update

from app.core.enums import FeedbackReason, RatingEnum, TurnStatus
from app.infrastructure.base_repository import BaseRepository
from app.modules.appraisal.models.records import AppraisalGeneration
from app.modules.conversation.models import Bookmark, ConversationThread, Feedback, InteractionTurn


class ConversationThreadRepository(BaseRepository[ConversationThread]):
    model = ConversationThread

    @staticmethod
    def _workspace_threads_where(workspace_id: uuid.UUID):
        # Thread sinh nền (turn nằm trong appraisal_generations) không hiện trong danh sách.
        appraisal_turn = (
            select(InteractionTurn.turn_id)
            .join(AppraisalGeneration, AppraisalGeneration.turn_id == InteractionTurn.turn_id)
            .where(InteractionTurn.thread_id == ConversationThread.thread_id)
        )
        return [
            ConversationThread.workspace_id == workspace_id,
            ~appraisal_turn.exists(),
        ]

    async def list_by_workspace(self, workspace_id: uuid.UUID, *, offset: int = 0, limit: int = 50):
        return await self.list(
            where=self._workspace_threads_where(workspace_id),
            order_by=[ConversationThread.updated_at.desc()],
            offset=offset,
            limit=limit,
        )

    async def count_by_workspace(self, workspace_id: uuid.UUID) -> int:
        return await self.count(where=self._workspace_threads_where(workspace_id))

    async def get_by_id_and_workspace(
        self, thread_id: uuid.UUID, workspace_id: uuid.UUID
    ) -> ConversationThread | None:
        return await self.session.scalar(
            select(ConversationThread).where(
                ConversationThread.thread_id == thread_id,
                ConversationThread.workspace_id == workspace_id,
            )
        )

    async def touch(self, thread_id: uuid.UUID) -> None:
        thread = await self.get(thread_id)
        if thread is not None:
            thread.updated_at = datetime.now(UTC)
            await self.session.flush()



class InteractionTurnRepository(BaseRepository[InteractionTurn]):
    model = InteractionTurn

    async def list_by_thread(self, thread_id: uuid.UUID, *, limit: int = 200) -> list[InteractionTurn]:
        return await self.list(
            where=[InteractionTurn.thread_id == thread_id], order_by=[InteractionTurn.created_at], limit=limit
        )

    async def get_by_id_and_thread(
        self, turn_id: uuid.UUID, thread_id: uuid.UUID
    ) -> InteractionTurn | None:
        return await self.session.scalar(
            select(InteractionTurn).where(
                InteractionTurn.turn_id == turn_id,
                InteractionTurn.thread_id == thread_id,
            )
        )

    async def list_recent_completed_by_thread(
        self, thread_id: uuid.UUID, limit: int = 6
    ) -> list[InteractionTurn]:
        if limit <= 0:
            return []
        rows = await self.list(
            where=[
                InteractionTurn.thread_id == thread_id,
                InteractionTurn.status == TurnStatus.COMPLETED,
            ],
            order_by=[InteractionTurn.created_at.desc()],
            limit=limit,
        )
        return list(reversed(rows))

    async def get_latest_turn_id(self, thread_id: uuid.UUID) -> uuid.UUID | None:
        return await self.session.scalar(
            select(InteractionTurn.turn_id)
            .where(InteractionTurn.thread_id == thread_id)
            .order_by(InteractionTurn.created_at.desc())
            .limit(1)
        )

    async def is_appraisal_thread(self, thread_id: uuid.UUID) -> bool:
        stmt = (
            select(AppraisalGeneration.turn_id)
            .join(InteractionTurn, AppraisalGeneration.turn_id == InteractionTurn.turn_id)
            .where(InteractionTurn.thread_id == thread_id)
            .limit(1)
        )
        return await self.session.scalar(stmt) is not None

    async def claim_for_resume(self, turn_id: uuid.UUID, expected: TurnStatus) -> bool:
        """Chuyển lượt về `PROCESSING` nguyên tử; `False` nếu trạng thái đã bị người khác đổi."""
        result = await self.session.execute(
            update(InteractionTurn)
            .where(InteractionTurn.turn_id == turn_id, InteractionTurn.status == expected)
            .values(status=TurnStatus.PROCESSING, final_answer=None)
        )
        return result.rowcount == 1


class BookmarkRepository(BaseRepository[Bookmark]):
    model = Bookmark

    async def get_for(self, user_id: uuid.UUID, turn_id: uuid.UUID) -> Bookmark | None:
        return await self.session.scalar(
            select(Bookmark).where(Bookmark.user_id == user_id, Bookmark.turn_id == turn_id)
        )

    async def map_by_turn_ids_for_user(
        self, user_id: uuid.UUID, turn_ids: Sequence[uuid.UUID]
    ) -> dict[uuid.UUID, Bookmark]:
        if not turn_ids:
            return {}
        rows = await self.list(
            where=[Bookmark.user_id == user_id, Bookmark.turn_id.in_(turn_ids)],
            limit=len(turn_ids),
        )
        return {bm.turn_id: bm for bm in rows}

    async def upsert_for_user_and_turn(
        self, user_id: uuid.UUID, turn_id: uuid.UUID, note: str | None
    ) -> Bookmark:
        existing = await self.get_for(user_id, turn_id)
        if existing is not None:
            existing.note = note
            await self.session.flush()
            return existing
        return await self.create(user_id=user_id, turn_id=turn_id, note=note)

    async def list_by_workspace_and_user(
        self,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        offset: int = 0,
        limit: int = 50,
    ) -> list[tuple[Bookmark, InteractionTurn, ConversationThread]]:
        stmt = (
            select(Bookmark, InteractionTurn, ConversationThread)
            .join(InteractionTurn, Bookmark.turn_id == InteractionTurn.turn_id)
            .join(ConversationThread, InteractionTurn.thread_id == ConversationThread.thread_id)
            .where(
                ConversationThread.workspace_id == workspace_id,
                Bookmark.user_id == user_id,
            )
            .order_by(Bookmark.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return [
            (bm, turn, thread)
            for bm, turn, thread in (await self.session.execute(stmt)).all()
        ]

    async def count_by_workspace_and_user(
        self,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> int:
        stmt = (
            select(func.count())
            .select_from(Bookmark)
            .join(InteractionTurn, Bookmark.turn_id == InteractionTurn.turn_id)
            .join(ConversationThread, InteractionTurn.thread_id == ConversationThread.thread_id)
            .where(
                ConversationThread.workspace_id == workspace_id,
                Bookmark.user_id == user_id,
            )
        )
        return int(await self.session.scalar(stmt) or 0)


class FeedbackRepository(BaseRepository[Feedback]):
    model = Feedback

    async def get_for(self, user_id: uuid.UUID, turn_id: uuid.UUID) -> Feedback | None:
        return await self.session.scalar(
            select(Feedback).where(Feedback.user_id == user_id, Feedback.turn_id == turn_id)
        )

    async def map_by_turn_ids_for_user(
        self, user_id: uuid.UUID, turn_ids: Sequence[uuid.UUID]
    ) -> dict[uuid.UUID, Feedback]:
        if not turn_ids:
            return {}
        rows = await self.list(
            where=[Feedback.user_id == user_id, Feedback.turn_id.in_(turn_ids)],
            limit=len(turn_ids),
        )
        return {fb.turn_id: fb for fb in rows}

    async def upsert_for_user_and_turn(
        self,
        user_id: uuid.UUID,
        turn_id: uuid.UUID,
        *,
        rating: RatingEnum,
        reasons: list[FeedbackReason],
        comment: str | None,
    ) -> Feedback:
        existing = await self.get_for(user_id, turn_id)
        if existing is not None:
            existing.rating = rating
            existing.reasons = reasons
            existing.comment = comment
            await self.session.flush()
            return existing
        return await self.create(
            user_id=user_id,
            turn_id=turn_id,
            rating=rating,
            reasons=reasons,
            comment=comment,
        )
