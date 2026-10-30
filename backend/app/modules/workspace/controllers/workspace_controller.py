from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import require_workspace_access
from app.modules.workspace.dtos.workspace import WorkspaceOut
from app.modules.workspace.models import Workspace

router = APIRouter(prefix="/workspaces", tags=["workspace"])


@router.get("/{workspace_id}", response_model=WorkspaceOut)
async def get_workspace(ws: Workspace = Depends(require_workspace_access)):
    """Ví dụ dùng `require_workspace_access` (NFR-002). Copy pattern này cho các endpoint trong workspace."""
    return ws


# TODO(ban): UC-02 danh sách workspace, tạo/phân công/thu hồi (admin), UC-05b source_documents.
