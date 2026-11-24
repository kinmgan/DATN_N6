from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_analyst, require_workspace_access
from app.infrastructure.database import get_session
from app.modules.external_query.dtos.external_query import (
    CicDirectQueryRequest,
    DirectCicQueryOut,
    DirectT24QueryOut,
    ExternalQueryRecordDetailOut,
    T24DirectQueryRequest,
    WorkspaceExternalContextOut,
)
from app.modules.external_query.services.external_query_service import ExternalQueryService
from app.modules.identity.models import User
from app.modules.workspace.models import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/external-queries", tags=["external_query"])


@router.get("/context", response_model=WorkspaceExternalContextOut)
async def get_external_query_context(
    ws: Workspace = Depends(require_workspace_access),
    session: AsyncSession = Depends(get_session),
):
    return await ExternalQueryService(session).get_workspace_context(ws.workspace_id)


@router.post("/cic", response_model=DirectCicQueryOut)
async def query_cic_direct(
    body: CicDirectQueryRequest,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(require_analyst),
    session: AsyncSession = Depends(get_session),
):
    return await ExternalQueryService(session).query_cic_direct(
        workspace_id=ws.workspace_id,
        user_id=user.user_id,
        requested_tax_code=body.tax_code,
    )


@router.post("/t24", response_model=DirectT24QueryOut)
async def query_t24_direct(
    body: T24DirectQueryRequest,
    ws: Workspace = Depends(require_workspace_access),
    user: User = Depends(require_analyst),
    session: AsyncSession = Depends(get_session),
):
    return await ExternalQueryService(session).query_t24_direct(
        workspace_id=ws.workspace_id,
        user_id=user.user_id,
        requested_cif=body.cif_code,
        start_date=body.start_date,
        end_date=body.end_date,
    )


@router.get("/{record_id}", response_model=ExternalQueryRecordDetailOut)
async def get_external_query_record_detail(
    record_id: uuid.UUID,
    ws: Workspace = Depends(require_workspace_access),
    session: AsyncSession = Depends(get_session),
):
    return await ExternalQueryService(session).get_record_detail_for_workspace(
        workspace_id=ws.workspace_id,
        record_id=record_id,
    )

