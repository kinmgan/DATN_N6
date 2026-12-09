from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, require_workspace_access
from app.api.sse import detached_sse_response, start_detached_stream
from app.modules.conversation.services.conversation_service import ConversationService
from app.modules.identity.models import User
from app.modules.investigation.dtos.investigation import AskRequest
from app.modules.workspace.models import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/threads/{thread_id}", tags=["investigation"])


@router.post("/ask")
async def ask(
    thread_id: uuid.UUID,
    body: AskRequest,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
):
    """Gửi câu hỏi và nhận tiến trình điều tra qua SSE (điều phối qua ConversationService.stream_turn)."""
    gen = ConversationService().stream_turn(
        ws.workspace_id, thread_id, user.user_id, body.query
    )
    first, rest = await start_detached_stream(gen)
    return detached_sse_response(first, rest)
