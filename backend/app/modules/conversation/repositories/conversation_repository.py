from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.enums import TurnStatus
from app.infrastructure.base_repository import BaseRepository
from app.modules.conversation.models import Bookmark, ConversationThread, Feedback, InteractionTurn


class ConversationThreadRepository(BaseRepository[ConversationThread]):
    model = ConversationThread

    async def list_by_workspace(self, workspace_id: uuid.UUID, *, offset: int = 0, limit: int = 50):
        return await self.list(
            where=[ConversationThread.workspace_id == workspace_id],
            order_by=[ConversationThread.updated_at.desc()],
            offset=offset,
            limit=limit,
        )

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


class BookmarkRepository(BaseRepository[Bookmark]):
    model = Bookmark

    async def get_for(self, user_id: uuid.UUID, turn_id: uuid.UUID) -> Bookmark | None:
        return await self.session.scalar(
            select(Bookmark).where(Bookmark.user_id == user_id, Bookmark.turn_id == turn_id)
        )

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


class FeedbackRepository(BaseRepository[Feedback]):
    model = Feedback

    async def get_for(self, user_id: uuid.UUID, turn_id: uuid.UUID) -> Feedback | None:
        return await self.session.scalar(
            select(Feedback).where(Feedback.user_id == user_id, Feedback.turn_id == turn_id)
        )
