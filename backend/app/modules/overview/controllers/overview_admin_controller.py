"""Controller quản lý template Overview (Admin only)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.infrastructure.database import get_session
from app.modules.identity.models import User
from app.modules.overview.dtos.overview_admin import (
    SectionCreate,
    SectionOut,
    SectionReorder,
    SectionUpdate,
    TemplateCreate,
    TemplateDetailOut,
    TemplateOut,
    TemplateUpdate,
)
from app.modules.overview.models import OverviewTemplate
from app.modules.overview.services.overview_template_service import OverviewTemplateService

router = APIRouter(prefix="/admin", tags=["overview-admin"])


def _svc(session: AsyncSession = Depends(get_session)) -> OverviewTemplateService:
    return OverviewTemplateService(session)


def _tpl_out(tpl: OverviewTemplate, count: int) -> TemplateOut:
    out = TemplateOut.model_validate(tpl)
    out.section_count = count
    return out


@router.get("/overview-templates", response_model=list[TemplateOut])
async def list_templates(_admin: User = Depends(require_admin), svc: OverviewTemplateService = Depends(_svc)):
    return [_tpl_out(t, n) for t, n in await svc.list_templates()]


@router.post("/overview-templates", response_model=TemplateOut, status_code=201)
async def create_template(
    body: TemplateCreate, admin: User = Depends(require_admin), svc: OverviewTemplateService = Depends(_svc)
):
    return _tpl_out(await svc.create_template(body, created_by=admin.user_id), 0)


@router.get("/overview-templates/{template_id}", response_model=TemplateDetailOut)
async def get_template(
    template_id: uuid.UUID, _admin: User = Depends(require_admin), svc: OverviewTemplateService = Depends(_svc)
):
    tpl, sections = await svc.get_detail(template_id)
    return TemplateDetailOut(
        **_tpl_out(tpl, len(sections)).model_dump(),
        sections=[SectionOut.model_validate(s) for s in sections],
    )


@router.patch("/overview-templates/{template_id}", response_model=TemplateOut)
async def update_template(
    template_id: uuid.UUID,
    body: TemplateUpdate,
    _admin: User = Depends(require_admin),
    svc: OverviewTemplateService = Depends(_svc),
):
    tpl = await svc.update_template(template_id, body)
    return _tpl_out(tpl, await svc.sections.count_by_template(template_id))


@router.delete("/overview-templates/{template_id}", status_code=204)
async def delete_template(
    template_id: uuid.UUID, _admin: User = Depends(require_admin), svc: OverviewTemplateService = Depends(_svc)
):
    await svc.delete_template(template_id)
    return Response(status_code=204)


@router.post("/overview-templates/{template_id}/activate", response_model=TemplateOut)
async def activate_template(
    template_id: uuid.UUID, _admin: User = Depends(require_admin), svc: OverviewTemplateService = Depends(_svc)
):
    tpl = await svc.activate_template(template_id)
    return _tpl_out(tpl, await svc.sections.count_by_template(template_id))


@router.post("/overview-templates/{template_id}/sections", response_model=SectionOut, status_code=201)
async def add_section(
    template_id: uuid.UUID,
    body: SectionCreate,
    _admin: User = Depends(require_admin),
    svc: OverviewTemplateService = Depends(_svc),
):
    return await svc.add_section(template_id, body)


@router.put("/overview-templates/{template_id}/sections/order", response_model=list[SectionOut])
async def reorder_sections(
    template_id: uuid.UUID,
    body: SectionReorder,
    _admin: User = Depends(require_admin),
    svc: OverviewTemplateService = Depends(_svc),
):
    return await svc.reorder_sections(template_id, body.section_ids)


@router.patch("/overview-sections/{section_id}", response_model=SectionOut)
async def update_section(
    section_id: uuid.UUID,
    body: SectionUpdate,
    _admin: User = Depends(require_admin),
    svc: OverviewTemplateService = Depends(_svc),
):
    return await svc.update_section(section_id, body)


@router.delete("/overview-sections/{section_id}", status_code=204)
async def delete_section(
    section_id: uuid.UUID, _admin: User = Depends(require_admin), svc: OverviewTemplateService = Depends(_svc)
):
    await svc.delete_section(section_id)
    return Response(status_code=204)
