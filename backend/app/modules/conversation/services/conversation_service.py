from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import TurnStatus
from app.core.exceptions import BadRequestError, NotFoundError
from app.modules.conversation.dtos.conversation import (
    ThreadCreate,
    ThreadDetailOut,
    TurnCreate,
    TurnOut,
    WorkspaceBookmarkOut,
)
from app.modules.conversation.models import ConversationThread, InteractionTurn
from app.modules.conversation.repositories.conversation_repository import (
    BookmarkRepository,
    ConversationThreadRepository,
    FeedbackRepository,
    InteractionTurnRepository,
)


def generate_mock_turn_answer(query: str) -> str:
    return (
        f"🤖 [Phản hồi mô phỏng] Hệ thống đã ghi nhận câu hỏi thẩm định của bạn:\n"
        f"> \"{query}\"\n\n"
        f"Hiện tại module xử lý chi tiết (RAG & Credit Investigation Agent) đang được tách biệt. "
        f"Lượt trao đổi này đã được ghi nhận thành công vào cơ sở dữ liệu."
    )


class ConversationService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.threads = ConversationThreadRepository(session)
        self.turns = InteractionTurnRepository(session)
        self.bookmarks = BookmarkRepository(session)
        self.feedbacks = FeedbackRepository(session)

    async def list_threads(
        self, workspace_id: uuid.UUID, *, offset: int = 0, limit: int = 50
    ) -> list[ConversationThread]:
        return await self.threads.list_by_workspace(workspace_id, offset=offset, limit=limit)

    async def create_thread(
        self, workspace_id: uuid.UUID, user_id: uuid.UUID, data: ThreadCreate
    ) -> ThreadDetailOut:
        raw_title = (data.title or "").strip()
        initial_query = (data.initial_query or "").strip()

        if raw_title:
            title = raw_title[:500]
        elif initial_query:
            title = initial_query[:80]
        else:
            title = "Cuộc trò chuyện mới"

        thread = await self.threads.create(workspace_id=workspace_id, title=title)
        turns_out: list[TurnOut] = []

        if initial_query:
            turn = await self.turns.create(
                thread_id=thread.thread_id,
                user_id=user_id,
                user_query=initial_query,
                final_answer=generate_mock_turn_answer(initial_query),
                status=TurnStatus.COMPLETED,
            )
            turns_out.append(TurnOut.model_validate(turn))

        return ThreadDetailOut(
            thread_id=thread.thread_id,
            workspace_id=thread.workspace_id,
            title=thread.title,
            created_at=thread.created_at,
            updated_at=thread.updated_at,
            turns=turns_out,
        )

    async def get_thread_detail(
        self, workspace_id: uuid.UUID, thread_id: uuid.UUID
    ) -> ThreadDetailOut:
        thread = await self.threads.get_by_id_and_workspace(thread_id, workspace_id)
        if thread is None:
            raise NotFoundError(
                "Luồng hội thoại không tồn tại",
                details={"thread_id": str(thread_id), "workspace_id": str(workspace_id)},
            )
        turns = await self.turns.list_by_thread(thread_id)
        return ThreadDetailOut(
            thread_id=thread.thread_id,
            workspace_id=thread.workspace_id,
            title=thread.title,
            created_at=thread.created_at,
            updated_at=thread.updated_at,
            turns=[TurnOut.model_validate(t) for t in turns],
        )

    async def create_turn(
        self,
        workspace_id: uuid.UUID,
        thread_id: uuid.UUID,
        user_id: uuid.UUID,
        data: TurnCreate,
    ) -> InteractionTurn:
        thread = await self.threads.get_by_id_and_workspace(thread_id, workspace_id)
        if thread is None:
            raise NotFoundError(
                "Luồng hội thoại không tồn tại",
                details={"thread_id": str(thread_id), "workspace_id": str(workspace_id)},
            )

        query_text = data.query.strip()
        if not query_text:
            raise BadRequestError("Nội dung câu hỏi không được để trống")

        turn = await self.turns.create(
            thread_id=thread.thread_id,
            user_id=user_id,
            user_query=query_text,
            final_answer=generate_mock_turn_answer(query_text),
            status=TurnStatus.COMPLETED,
        )
        await self.threads.touch(thread.thread_id)
        return turn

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

    # TODO(ban): UC-09 bookmark (UNIQUE user+turn), UC-10 feedback (UNIQUE user+turn;
    # có thể ghi điểm lên Langfuse: get_telemetry().score(trace_id, "feedback", 1 if GOOD else 0)).

