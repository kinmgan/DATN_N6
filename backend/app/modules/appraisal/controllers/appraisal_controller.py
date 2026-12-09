"""API trang thẩm định của chuyên viên: `/api/v1/workspaces/{workspace_id}/appraisal` (phần đọc)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_workspace_read_access
from app.infrastructure.database import get_session
from app.modules.appraisal.dtos.appraisal_page import PageDetail, PageSummary, SectionView
from app.modules.appraisal.services.page_read_service import AppraisalPageReadService
from app.modules.workspace.models import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/appraisal", tags=["appraisal"])


@router.get("/pages", response_model=list[PageSummary])
async def list_pages(
    workspace: Workspace = Depends(require_workspace_read_access),
    session: AsyncSession = Depends(get_session),
) -> list[PageSummary]:
    return await AppraisalPageReadService(session).list_pages(workspace.workspace_id)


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
