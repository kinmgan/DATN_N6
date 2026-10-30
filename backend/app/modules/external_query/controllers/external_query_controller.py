from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/workspaces/{workspace_id}/external-queries", tags=["external_query"])

# TODO(ban): UC-05 POST tra cứu CIC/T24/DMS (dùng Depends(require_workspace_access)).
