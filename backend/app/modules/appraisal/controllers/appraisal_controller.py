"""API trang thẩm định của chuyên viên: `/api/v1/workspaces/{workspace_id}/appraisal` (phần đọc)."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_access, require_workspace_read_access
from app.infrastructure.database import get_session
from app.modules.appraisal.dtos.appraisal_page import (
    FlowOut,
    GeneratePendingOut,
    PageDetail,
    PageSummary,
    SectionView,
)
from app.modules.appraisal.dtos.appraisal_page_write import (
    DisableIn,
    EnableIn,
    FieldOverrideOut,
    FieldStateOut,
    GenerateIn,
    GenerateOut,
    HistoryEventOut,
    OverrideFieldIn,
    RefreshOut,
    SavePageIn,
    SavePageOut,
)
from app.modules.appraisal.services.page_read_service import AppraisalPageReadService
from app.modules.appraisal.services.page_write_service import AppraisalPageWriteService
from app.modules.identity.models import User
from app.modules.workspace.models import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/appraisal", tags=["appraisal"])


@router.get("/pages", response_model=list[PageSummary])
async def list_pages(
    workspace: Workspace = Depends(require_workspace_read_access),
    session: AsyncSession = Depends(get_session),
) -> list[PageSummary]:
    return await AppraisalPageReadService(session).list_pages(workspace.workspace_id)


@router.get("/flow", response_model=FlowOut)
async def get_flow(
    workspace: Workspace = Depends(require_workspace_read_access),
    session: AsyncSession = Depends(get_session),
) -> FlowOut:
    """4 giai đoạn thẩm định: kết luận, khóa và tiến độ sinh của từng giai đoạn."""
    return await AppraisalPageReadService(session).get_flow(workspace.workspace_id)


@router.post("/generate-pending", response_model=GeneratePendingOut, status_code=202)
async def generate_pending(
    workspace: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> GeneratePendingOut:
    """Sinh các mục chưa có lần sinh nào của những giai đoạn đang mở."""
    accepted = await AppraisalPageWriteService(session).generate_pending(workspace.workspace_id, user.user_id)
    return GeneratePendingOut(accepted=accepted)


@router.get("/pages/{page_id}", response_model=PageDetail)
async def get_page(
    page_id: uuid.UUID,
    workspace: Workspace = Depends(require_workspace_read_access),
    session: AsyncSession = Depends(get_session),
) -> PageDetail:
    return await AppraisalPageReadService(session).get_page(workspace, page_id)


@router.get("/generations/{generation_id}", response_model=SectionView)
async def get_generation(
    generation_id: uuid.UUID,
    workspace: Workspace = Depends(require_workspace_read_access),
    session: AsyncSession = Depends(get_session),
) -> SectionView:
    return await AppraisalPageReadService(session).get_generation_view(workspace.workspace_id, generation_id)


@router.get("/history", response_model=list[HistoryEventOut])
async def list_history(
    page_id: uuid.UUID | None = None,
    block_id: str | None = None,
    user_id: uuid.UUID | None = None,
    before: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    workspace: Workspace = Depends(require_workspace_read_access),
    session: AsyncSession = Depends(get_session),
) -> list[HistoryEventOut]:
    return await AppraisalPageWriteService(session).list_history(
        workspace.workspace_id, page_id=page_id, block_id=block_id, user_id=user_id, before=before, limit=limit
    )


@router.put("/pages/{page_id}", response_model=SavePageOut)
async def save_page(
    page_id: uuid.UUID,
    body: SavePageIn,
    workspace: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> SavePageOut:
    return await AppraisalPageWriteService(session).save_page(
        workspace.workspace_id,
        user.user_id,
        page_id,
        body.base_version_no,
        body.doc,
        resolutions=body.resolutions,
        resolved_version_no=body.resolved_version_no,
    )


@router.post("/sections/{section_id}/generate", response_model=GenerateOut, status_code=202)
async def generate_section_endpoint(
    section_id: uuid.UUID,
    body: GenerateIn | None = None,
    workspace: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> GenerateOut:
    hint = body.hint if body is not None else None
    await AppraisalPageWriteService(session).request_generation(workspace.workspace_id, user.user_id, section_id, hint)
    return GenerateOut(section_id=section_id)


@router.post("/pages/{page_id}/refresh", response_model=RefreshOut, status_code=202)
async def refresh_page(
    page_id: uuid.UUID,
    workspace: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> RefreshOut:
    return await AppraisalPageWriteService(session).refresh_page(workspace.workspace_id, user.user_id, page_id)


@router.post("/fields/{field_id}/disable", response_model=FieldStateOut)
async def disable_field(
    field_id: uuid.UUID,
    body: DisableIn,
    workspace: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> FieldStateOut:
    return await AppraisalPageWriteService(session).disable_field(
        workspace.workspace_id,
        user.user_id,
        field_id,
        generation_id=body.generation_id,
        reasons=body.reasons,
        comment=body.comment,
    )


@router.post("/fields/{field_id}/enable", response_model=FieldStateOut)
async def enable_field(
    field_id: uuid.UUID,
    body: EnableIn | None = None,
    workspace: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> FieldStateOut:
    return await AppraisalPageWriteService(session).enable_field(
        workspace.workspace_id, user.user_id, field_id, body.comment if body is not None else None
    )


@router.post("/fields/{field_id}/override", response_model=FieldOverrideOut)
async def override_field(
    field_id: uuid.UUID,
    body: OverrideFieldIn,
    workspace: Workspace = Depends(require_workspace_access),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> FieldOverrideOut:
    return await AppraisalPageWriteService(session).override_field(
        workspace.workspace_id,
        user.user_id,
        field_id,
        generation_id=body.generation_id,
        value_text=body.value_text,
        comment=body.comment,
    )
