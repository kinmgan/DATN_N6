from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator, AsyncIterator
from typing import Any

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_access
from app.api.sse import (
    cancel_detached_run,
    detached_sse_response,
    sse_event,
    sse_response,
    start_detached_stream,
    subscribe_detached_run,
)
from app.core.enums import TurnStatus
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
    response: Response,
    ws: Workspace = Depends(require_workspace_access),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
):
    svc = ConversationService(session)
    total = await svc.count_threads(ws.workspace_id)
    response.headers["X-Total-Count"] = str(total)
    return await svc.list_threads(ws.workspace_id, offset=offset, limit=limit)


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


@router.get("/threads/{thread_id}/turns/{turn_id}/stream")
async def attach_thread_turn_stream(
    thread_id: uuid.UUID,
    turn_id: uuid.UUID,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
):
    """Nối lại vào luồng SSE của lượt đang chạy nền sau khi chuyên viên rời trang hoặc F5."""
    turn_out = await ConversationService().get_turn_detail_isolated(
        ws.workspace_id, thread_id, turn_id, user_id=user.user_id
    )
    sub = subscribe_detached_run(turn_id)
    if sub is not None:
        async def live_events() -> AsyncIterator[str]:
            async for ev in sub:
                yield sse_event(ev["type"], ev)

        return sse_response(live_events())

    if turn_out.status in (TurnStatus.COMPLETED, TurnStatus.OUT_OF_SCOPE):
        run_id_str = (
            str(turn_out.investigation_run_id)
            if turn_out.investigation_run_id is not None
            else None
        )
        final_payload = {
            "type": "final",
            "turn": turn_out.model_dump(mode="json"),
            "run_id": run_id_str,
            "termination": turn_out.termination_reason,
        }

        async def done_events() -> AsyncIterator[str]:
            yield sse_event("final", final_payload)

        return sse_response(done_events())

    if turn_out.status == TurnStatus.CANCELED:
        canceled_payload = {
            "type": "canceled",
            "turn_id": str(turn_id),
            "run_id": (
                str(turn_out.investigation_run_id)
                if turn_out.investigation_run_id is not None
                else None
            ),
            "message": "Lượt hỏi đáp đã dừng.",
        }

        async def canceled_events() -> AsyncIterator[str]:
            yield sse_event("canceled", canceled_payload)

        return sse_response(canceled_events())

    if turn_out.status == TurnStatus.FAILED:
        async def failed_events() -> AsyncIterator[str]:
            yield sse_event(
                "error",
                {"type": "error", "message": "Lượt hỏi đáp gặp lỗi xử lý."},
            )

        return sse_response(failed_events())

    return Response(status_code=204)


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
    """Chạy lượt trong task nền (không bị huỷ khi client rời trang); lỗi kiểm tra trước sự kiện đầu
    được ném lại để thành đúng mã HTTP."""
    first, rest = await start_detached_stream(gen)
    return detached_sse_response(first, rest)


@router.post("/threads/{thread_id}/turns/{turn_id}/cancel", response_model=TurnOut)
async def cancel_thread_turn(
    thread_id: uuid.UUID,
    turn_id: uuid.UUID,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
):
    # Lượt chạy ở task nền: huỷ task trước (nó tự đồng bộ CANCELED), rồi cancel_turn (idempotent)
    await cancel_detached_run(turn_id)
    return await ConversationService().cancel_turn(
        ws.workspace_id, thread_id, turn_id, user_id=user.user_id
    )


@router.get("/bookmarks", response_model=list[WorkspaceBookmarkOut])
async def list_workspace_bookmarks(
    response: Response,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
):
    svc = ConversationService(session)
    total = await svc.count_workspace_bookmarks(ws.workspace_id, user.user_id)
    response.headers["X-Total-Count"] = str(total)
    return await svc.list_workspace_bookmarks(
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

