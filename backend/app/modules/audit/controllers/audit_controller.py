from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.infrastructure.database import get_session
from app.modules.audit.services.audit_service import AuditService
from app.modules.external_query.dtos.external_query import ExternalQueryRecordOut

router = APIRouter(prefix="/audit", tags=["audit"], dependencies=[Depends(require_admin)])


@router.get("/external-queries", response_model=list[ExternalQueryRecordOut])
async def list_external_queries(
    workspace_id: uuid.UUID | None = None,
    system_code: str | None = None,
    user_id: uuid.UUID | None = None,
    run_id: uuid.UUID | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
):
    return await AuditService(session).list_external_access_logs(
        workspace_id=workspace_id,
        system_code=system_code,
        user_id=user_id,
        run_id=run_id,
        since=since,
        until=until,
        offset=offset,
        limit=limit,
    )
