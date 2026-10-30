from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/workspaces/{workspace_id}/threads", tags=["conversation"])

# TODO(ban): UC-08/09/10 threads, turns, bookmarks, feedbacks (Depends(require_workspace_access)).
