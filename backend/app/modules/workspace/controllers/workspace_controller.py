from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import UserRole
from app.core.exceptions import NotFoundError
from app.infrastructure.database import get_session
from app.modules.identity.models import User
from app.modules.workspace.dtos.workspace import (
    SourceDocumentOut,
    WorkspaceDetailOut,
    WorkspaceListItemOut,
)
from app.modules.workspace.repositories.workspace_repository import WorkspaceRepository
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


@router.get("/{workspace_id}", response_model=WorkspaceDetailOut)
async def get_workspace(
    workspace_id: uuid.UUID,
    # _user: User = Depends(get_current_user),  # Bỏ qua xác thực JWT
    session: AsyncSession = Depends(get_session),
):
    """Lấy thông tin chi tiết một Workspace."""
    repo = WorkspaceRepository(session)
    res = await repo.get_workspace_detail(workspace_id)
    if not res:
        raise NotFoundError("Workspace không tồn tại")

    ws, app, comp, docs = res
    return WorkspaceDetailOut(
        workspace_id=ws.workspace_id,
        credit_application_id=app.application_id,
        title=ws.title,
        status=ws.status,
        company_name=comp.company_name,
        tax_code=comp.tax_code,
        requested_amount=app.requested_amount,
        currency=app.currency,
        loan_term_months=app.loan_term_months,
        facility_type=app.facility_type,
        loan_purpose=app.loan_purpose,
        created_at=ws.created_at,
        documents=[SourceDocumentOut.model_validate(d) for d in docs],
    )
