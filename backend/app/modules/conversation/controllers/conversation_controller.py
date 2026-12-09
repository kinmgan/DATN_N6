from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator, AsyncIterator
from typing import Any

import anyio
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_access
from app.api.sse import sse_event, sse_response
from app.infrastructure.database import get_session
from app.modules.conversation.dtos.conversation import (
    BookmarkCreate,
    BookmarkOut,
    FeedbackCreate,
    FeedbackOut,
    ThreadCreate,
    ThreadDetailOut,
    ThreadOut,
    ThreadUpdate,
    TurnCreate,
    TurnOut,
    WorkspaceBookmarkOut,
)
from app.modules.conversation.services.conversation_service import ConversationService
from app.modules.identity.models import User
from app.modules.workspace.models import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["conversation"])


@router.get("/threads", response_model=list[ThreadOut])
async def list_workspace_threads(
    ws: Workspace = Depends(require_workspace_access),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
):
    return await ConversationService(session).list_threads(
        ws.workspace_id, offset=offset, limit=limit
    )


@router.post("/threads", response_model=ThreadDetailOut, status_code=201)
async def create_workspace_thread(
    body: ThreadCreate,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    return await ConversationService(session).create_thread(
        ws.workspace_id, user.user_id, body
    )


@router.get("/threads/{thread_id}", response_model=ThreadDetailOut)
async def get_workspace_thread(
    thread_id: uuid.UUID,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    return await ConversationService(session).get_thread_detail(
        ws.workspace_id, thread_id, user_id=user.user_id
    )


@router.patch("/threads/{thread_id}", response_model=ThreadOut)
async def update_workspace_thread(
    thread_id: uuid.UUID,
    body: ThreadUpdate,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    return await ConversationService(session).update_thread(
        ws.workspace_id, thread_id, body
    )


@router.post("/threads/{thread_id}/turns", response_model=TurnOut, status_code=201)
async def create_thread_turn(
    thread_id: uuid.UUID,
    body: TurnCreate,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    return await ConversationService(session).create_turn(
        ws.workspace_id, thread_id, user.user_id, body
    )


@router.post("/threads/{thread_id}/turns/stream")
async def stream_thread_turn(
    thread_id: uuid.UUID,
    body: TurnCreate,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
):
    gen = ConversationService().stream_turn(
        ws.workspace_id, thread_id, user.user_id, body.query
    )
    return await _stream_events(gen)


@router.post("/threads/{thread_id}/turns/{turn_id}/resume/stream")
async def resume_thread_turn(
    thread_id: uuid.UUID,
    turn_id: uuid.UUID,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
):
    """Chạy tiếp lượt điều tra bị dừng / lỗi / treo (409 nếu không đủ điều kiện)."""
    gen = ConversationService().resume_turn(ws.workspace_id, thread_id, turn_id, user.user_id)
    return await _stream_events(gen)


async def _stream_events(gen: AsyncGenerator[dict[str, Any], None]) -> StreamingResponse:
    """Lấy sự kiện đầu trước khi trả response để lỗi kiểm tra thành đúng mã HTTP."""
    first_event = await anext(gen)

    async def events() -> AsyncIterator[str]:
        try:
            yield sse_event(first_event["type"], first_event)
            async for ev in gen:
                yield sse_event(ev["type"], ev)
        finally:
            with anyio.CancelScope(shield=True):
                await gen.aclose()

    return sse_response(events())


@router.post("/threads/{thread_id}/turns/{turn_id}/cancel", response_model=TurnOut)
async def cancel_thread_turn(
    thread_id: uuid.UUID,
    turn_id: uuid.UUID,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
):
    return await ConversationService().cancel_turn(
        ws.workspace_id, thread_id, turn_id, user_id=user.user_id
    )


@router.get("/bookmarks", response_model=list[WorkspaceBookmarkOut])
async def list_workspace_bookmarks(
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
):
    return await ConversationService(session).list_workspace_bookmarks(
        ws.workspace_id, user.user_id, offset=offset, limit=limit
    )


@router.put(
    "/threads/{thread_id}/turns/{turn_id}/bookmark",
    response_model=BookmarkOut,
)
async def upsert_turn_bookmark(
    thread_id: uuid.UUID,
    turn_id: uuid.UUID,
    body: BookmarkCreate,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    return await ConversationService(session).upsert_bookmark(
        ws.workspace_id, thread_id, turn_id, user.user_id, body
    )


@router.delete(
    "/threads/{thread_id}/turns/{turn_id}/bookmark",
    status_code=204,
)
async def delete_turn_bookmark(
    thread_id: uuid.UUID,
    turn_id: uuid.UUID,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    await ConversationService(session).delete_bookmark(
        ws.workspace_id, thread_id, turn_id, user.user_id
    )


@router.put(
    "/threads/{thread_id}/turns/{turn_id}/feedback",
    response_model=FeedbackOut,
)
async def upsert_turn_feedback(
    thread_id: uuid.UUID,
    turn_id: uuid.UUID,
    body: FeedbackCreate,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    return await ConversationService(session).upsert_feedback(
        ws.workspace_id, thread_id, turn_id, user.user_id, body
    )


@router.delete(
    "/threads/{thread_id}/turns/{turn_id}/feedback",
    status_code=204,
)
async def delete_turn_feedback(
    thread_id: uuid.UUID,
    turn_id: uuid.UUID,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    await ConversationService(session).delete_feedback(
        ws.workspace_id, thread_id, turn_id, user.user_id
    )

