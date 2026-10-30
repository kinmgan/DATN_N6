from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, require_workspace_access
from app.api.sse import sse_event, sse_response
from app.modules.identity.models import User
from app.modules.investigation.dtos.investigation import AskRequest
from app.modules.investigation.services.investigation_service import InvestigationService
from app.modules.workspace.models import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/threads/{thread_id}", tags=["investigation"])


@router.post("/ask")
async def ask(
    thread_id: uuid.UUID,
    body: AskRequest,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
):
    """Gửi câu hỏi và nhận tiến trình điều tra qua SSE (event: run_started | step | token | evidence | final | error).

    Khung nối dây - logic thật nằm ở InvestigationService / agent.
    """

    async def events() -> AsyncIterator[str]:
        async for ev in InvestigationService().stream(
            workspace_id=ws.workspace_id, user_id=user.user_id, thread_id=thread_id, query=body.query
        ):
            yield sse_event(ev["type"], ev)

    return sse_response(events())
