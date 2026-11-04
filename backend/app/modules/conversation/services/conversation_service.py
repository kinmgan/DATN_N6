from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.conversation.dtos.conversation import WorkspaceBookmarkOut
from app.modules.conversation.models import ConversationThread
from app.modules.conversation.repositories.conversation_repository import (
    BookmarkRepository,
    ConversationThreadRepository,
    FeedbackRepository,
    InteractionTurnRepository,
)


class ConversationService:
    def __init__(self, session: AsyncSession):
        self.threads = ConversationThreadRepository(session)
        self.turns = InteractionTurnRepository(session)
        self.bookmarks = BookmarkRepository(session)
        self.feedbacks = FeedbackRepository(session)

    async def list_threads(
        self, workspace_id: uuid.UUID, *, offset: int = 0, limit: int = 50
    ) -> list[ConversationThread]:
        return await self.threads.list_by_workspace(workspace_id, offset=offset, limit=limit)

    async def list_workspace_bookmarks(
        self, workspace_id: uuid.UUID, user_id: uuid.UUID, *, offset: int = 0, limit: int = 50
    ) -> list[WorkspaceBookmarkOut]:
        rows = await self.bookmarks.list_by_workspace_and_user(
            workspace_id, user_id, offset=offset, limit=limit
        )
        return [
            WorkspaceBookmarkOut(
                bookmark_id=bm.bookmark_id,
                turn_id=turn.turn_id,
                thread_id=thread.thread_id,
                thread_title=thread.title,
                user_query=turn.user_query,
                final_answer=turn.final_answer,
                note=bm.note,
                created_at=bm.created_at,
            )
            for bm, turn, thread in rows
        ]

    # TODO(ban): UC-08 thread/turn, UC-09 bookmark (UNIQUE user+turn), UC-10 feedback (UNIQUE user+turn;
    # có thể ghi điểm lên Langfuse: get_telemetry().score(trace_id, "feedback", 1 if GOOD else 0)).
