from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_analyst, require_workspace_access
from app.infrastructure.database import get_session
from app.modules.identity.models import User
from app.modules.workspace.dtos.workspace import WorkspaceOut
from app.modules.workspace.models import Workspace
from app.modules.workspace.services.workspace_service import WorkspaceService

router = APIRouter(prefix="/workspaces", tags=["workspace"])


@router.get("", response_model=list[WorkspaceOut])
async def list_my_workspaces(
    user: User = Depends(require_analyst),
    session: AsyncSession = Depends(get_session),
):
    return await WorkspaceService(session).list_for_user(user)


@router.get("/{workspace_id}", response_model=WorkspaceOut)
async def get_workspace(ws: Workspace = Depends(require_workspace_access)):
    """Lấy thông tin chi tiết một Workspace (kiểm tra quyền truy cập theo NFR-002)."""
    return ws
