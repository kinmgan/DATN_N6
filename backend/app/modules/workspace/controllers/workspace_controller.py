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

router = APIRouter(prefix="/workspaces", tags=["workspace"])


@router.get("", response_model=list[WorkspaceListItemOut])
async def list_assigned_workspaces(
    # _user: User = Depends(get_current_user),  # Bỏ qua xác thực JWT
    session: AsyncSession = Depends(get_session),
):
    """Lấy danh sách các workspace mà Credit Analyst đang được phân công."""
    repo = WorkspaceRepository(session)

    # Tìm user analyst mặc định trong DB (nếu có)
    analyst_user = await session.scalar(
        select(User).where(User.role == UserRole.ANALYST).limit(1)
    )
    analyst_id = analyst_user.user_id if analyst_user else None

    # Lấy các workspace được phân công (nếu có analyst_id thì lọc theo analyst_id, nếu không thì lấy tất cả workspace được phân công)
    rows = await repo.list_assigned_workspaces(analyst_id=analyst_id)
    if not rows:
        rows = await repo.list_assigned_workspaces(analyst_id=None)
    if not rows:
        stmt = (
            select(Workspace, CreditApplication, Company)
            .join(CreditApplication, Workspace.credit_application_id == CreditApplication.application_id)
            .join(Company, CreditApplication.company_id == Company.company_id)
            .order_by(Workspace.created_at.desc())
        )
        rows = list((await session.execute(stmt)).all())

    return [
        WorkspaceListItemOut(
            workspace_id=ws.workspace_id,
            credit_application_id=app.application_id,
            title=ws.title,
            status=ws.status,
            company_name=comp.company_name,
            tax_code=comp.tax_code,
            requested_amount=app.requested_amount,
            currency=app.currency,
            created_at=ws.created_at,
        )
        for ws, app, comp in rows
    ]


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
