from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.core.enums import ApplicationStatus
from app.infrastructure.database import get_session
from app.infrastructure.redis import subscribe_workspace_events
from app.modules.credit.dtos.credit import (
    AssignAnalystRequest,
    AssignmentResultOut,
    CloseApplicationRequest,
    CreditApplicationDetailOut,
    CreditApplicationListResponse,
    ProcessApplicationRequest,
    ProcessResultOut,
    RetryApplicationRequest,
    RetryApplicationResultOut,
)
from app.modules.credit.services.credit_service import CreditService
from app.modules.identity.models import User

router = APIRouter(prefix="/credit", tags=["credit"])


def _svc(session: AsyncSession = Depends(get_session)) -> CreditService:
    return CreditService(session)


@router.get("/applications", response_model=CreditApplicationListResponse)
async def get_all_credit_application(
    search: str | None = Query(None, description="Tìm kiếm theo ID hồ sơ, tên công ty, mã số thuế"),
    status: ApplicationStatus | None = Query(None, description="Lọc theo trạng thái hồ sơ"),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    _user: User = Depends(require_admin),
    svc: CreditService = Depends(_svc),
):
    """Lấy danh sách hồ sơ vay"""
    return await svc.get_all_credit_application(
        search=search,
        status=status,
        offset=offset,
        limit=limit,
    )


@router.get("/applications/events")
async def stream_application_events(
    request: Request,
    _admin: User = Depends(require_admin),
) -> StreamingResponse:
    """Stream sự kiện realtime (SSE) cho Admin khi worker xử lý xong hồ sơ (CREATED -> READY)."""

    async def event_generator():
        yield f"data: {json.dumps({'type': 'connected'})}\n\n"
        async for event in subscribe_workspace_events(poll_timeout=15.0):
            if await request.is_disconnected():
                break
            if event is not None:
                yield f"data: {json.dumps(event)}\n\n"
            else:
                yield ": keep-alive\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/applications/{application_id}", response_model=CreditApplicationDetailOut)
async def get_application_details(
    application_id: uuid.UUID,
    _user: User = Depends(require_admin),
    svc: CreditService = Depends(_svc),
):
    """Lấy chi tiết hồ sơ vay"""
    return await svc.get_application_details(application_id)



@router.post("/applications/{application_id}/process", response_model=ProcessResultOut)
async def process_application(
    application_id: uuid.UUID,
    body: ProcessApplicationRequest | None = None,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
    svc: CreditService = Depends(_svc),
):
    analyst_id = body.analyst_id if body else None

    saved_workspace, app_status, app = await svc.process_application(
        application_id=application_id,
        admin_user=admin,
        analyst_id=analyst_id,
    )

    await svc.applications.save_credit_application(app)
    await session.commit()

    analyst_name = None
    if analyst_id:
        analyst_user = await session.get(User, analyst_id)
        analyst_name = analyst_user.username if analyst_user else None

    return ProcessResultOut(
        application_id=app.application_id,
        application_status=app_status,
        workspace_id=saved_workspace.workspace_id,
        workspace_status=saved_workspace.status,
        assigned_analyst_id=analyst_id,
        assigned_analyst_name=analyst_name,
        message="Đã tiếp nhận hồ sơ và bắt đầu chuẩn bị tài liệu thẩm định.",
    )


@router.post("/applications/{application_id}/retry", response_model=RetryApplicationResultOut)
async def retry_application_processing(
    application_id: uuid.UUID,
    body: RetryApplicationRequest | None = None,
    admin: User = Depends(require_admin),
    svc: CreditService = Depends(_svc),
):
    """Kích hoạt đồng bộ và bóc tách lại cho Workspace / tài liệu bị lỗi của hồ sơ vay."""
    doc_id = body.doc_id if body else None
    return await svc.retry_application_processing(
        application_id=application_id,
        admin_user=admin,
        doc_id=doc_id,
    )


@router.post("/applications/{application_id}/close", response_model=CreditApplicationDetailOut)
async def close_credit_application(
    application_id: uuid.UUID,
    body: CloseApplicationRequest | None = None,
    admin: User = Depends(require_admin),
    svc: CreditService = Depends(_svc),
):
    reason = body.reason if body else None
    return await svc.close_application(
        application_id=application_id,
        admin_user=admin,
        reason=reason,
    )

@router.post("/applications/sync-los")
async def sync_los_applications(
    admin: User = Depends(require_admin),
    svc: CreditService = Depends(_svc),
):
    synced = await svc.sync_los_applications()
    return {"synced": synced, "message": f"Đã đồng bộ {synced} hồ sơ mới từ LOS"}


@router.put("/applications/{application_id}/assignment", response_model=AssignmentResultOut)
async def update_application_assignment(
    application_id: uuid.UUID,
    payload: AssignAnalystRequest,
    admin: User = Depends(require_admin),
    svc: CreditService = Depends(_svc),
):
    """Gán, đổi hoặc gỡ chuyên viên phụ trách Workspace của hồ sơ vay."""
    return await svc.update_application_assignment(
        application_id=application_id,
        admin_user=admin,
        analyst_id=payload.analyst_id,
    )


@router.delete("/applications/{application_id}/assignment", response_model=AssignmentResultOut)
async def revoke_application_assignment(
    application_id: uuid.UUID,
    admin: User = Depends(require_admin),
    svc: CreditService = Depends(_svc),
):
    """Gỡ chuyên viên phụ trách khỏi Workspace của hồ sơ vay."""
    return await svc.update_application_assignment(
        application_id=application_id,
        admin_user=admin,
        analyst_id=None,
    )
