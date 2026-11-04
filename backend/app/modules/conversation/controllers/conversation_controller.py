from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_access
from app.infrastructure.database import get_session
from app.modules.conversation.dtos.conversation import ThreadOut, WorkspaceBookmarkOut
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


# TODO(ban): UC-08/09/10 threads, turns, bookmarks, feedbacks (Depends(require_workspace_access)).
