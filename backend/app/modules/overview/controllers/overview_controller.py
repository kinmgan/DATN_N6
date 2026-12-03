"""Controller Overview cho chuyên viên (phải được phân công vào workspace)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_access
from app.infrastructure.database import get_session
from app.modules.identity.models import User
from app.modules.overview.dtos.overview_user import GenerateOverviewIn, GenerateOverviewOut, OverviewOut
from app.modules.overview.services.overview_service import OverviewService
from app.modules.workspace.models import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["overview"])


@router.get("/overview", response_model=OverviewOut)
async def get_workspace_overview(
    ws: Workspace = Depends(require_workspace_access),
    session: AsyncSession = Depends(get_session),
):
    return await OverviewService(session).get_overview(ws.workspace_id)


@router.post("/overview/generate", response_model=GenerateOverviewOut, status_code=202)
async def generate_workspace_overview(
    body: GenerateOverviewIn | None = None,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    return await OverviewService(session).generate(
        user.user_id, ws.workspace_id, body.section_ids if body is not None else None
    )
