from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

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

    # TODO(ban): UC-08 thread/turn, UC-09 bookmark (UNIQUE user+turn), UC-10 feedback (UNIQUE user+turn;
    # có thể ghi điểm lên Langfuse: get_telemetry().score(trace_id, "feedback", 1 if GOOD else 0)).
