from __future__ import annotations

import uuid

from sqlalchemy import select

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


class InteractionTurnRepository(BaseRepository[InteractionTurn]):
    model = InteractionTurn

    async def list_by_thread(self, thread_id: uuid.UUID, *, limit: int = 200) -> list[InteractionTurn]:
        return await self.list(
            where=[InteractionTurn.thread_id == thread_id], order_by=[InteractionTurn.created_at], limit=limit
        )


class BookmarkRepository(BaseRepository[Bookmark]):
    model = Bookmark

    async def get_for(self, user_id: uuid.UUID, turn_id: uuid.UUID) -> Bookmark | None:
        return await self.session.scalar(
            select(Bookmark).where(Bookmark.user_id == user_id, Bookmark.turn_id == turn_id)
        )


class FeedbackRepository(BaseRepository[Feedback]):
    model = Feedback

    async def get_for(self, user_id: uuid.UUID, turn_id: uuid.UUID) -> Feedback | None:
        return await self.session.scalar(
            select(Feedback).where(Feedback.user_id == user_id, Feedback.turn_id == turn_id)
        )
