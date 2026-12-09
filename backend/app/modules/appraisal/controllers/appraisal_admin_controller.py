"""Controller quản lý template thẩm định và catalog (Admin only)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.infrastructure.database import get_session
from app.modules.appraisal.dtos.appraisal_admin import (
    AppraisalCatalogOut,
    FieldCreate,
    FieldOut,
    FieldReorder,
    FieldUpdate,
    PageCreate,
    PageDetailOut,
    PageOut,
    PageReorder,
    PageUpdate,
    SectionCreate,
    SectionDetailOut,
    SectionOut,
    SectionReorder,
    SectionUpdate,
    TemplateCreate,
    TemplateDetailOut,
    TemplateOut,
    TemplateUpdate,
)
from app.modules.appraisal.models import AppraisalTemplate
from app.modules.appraisal.services.template_service import (
    AppraisalTemplateService,
    SectionTree,
    TemplateTree,
    get_catalog,
)
from app.modules.identity.models import User

router = APIRouter(prefix="/admin", tags=["appraisal-admin"])


def _svc(session: AsyncSession = Depends(get_session)) -> AppraisalTemplateService:
    return AppraisalTemplateService(session)


def _tpl_out(tpl: AppraisalTemplate, page_count: int, section_count: int) -> TemplateOut:
    out = TemplateOut.model_validate(tpl)
    out.page_count = page_count
    out.section_count = section_count
    return out


def _section_detail_out(tree: SectionTree) -> SectionDetailOut:
    return SectionDetailOut(
        **SectionOut.model_validate(tree.section).model_dump(),
        fields=[FieldOut.model_validate(f) for f in tree.fields],
    )


def _tree_out(tree: TemplateTree) -> TemplateDetailOut:
    return TemplateDetailOut(
        **_tpl_out(tree.template, tree.page_count, tree.section_count).model_dump(),
        pages=[
            PageDetailOut(
                **PageOut.model_validate(p.page).model_dump(),
                sections=[_section_detail_out(s) for s in p.sections],
            )
            for p in tree.pages
        ],
    )


# ── Catalog ──────────────────────────────────────────────────────────────────


@router.get("/appraisal-catalog", response_model=AppraisalCatalogOut)
async def get_appraisal_catalog(_admin: User = Depends(require_admin)):
    return get_catalog()


# ── Template ─────────────────────────────────────────────────────────────────


@router.get("/appraisal-templates", response_model=list[TemplateOut])
async def list_templates(_admin: User = Depends(require_admin), svc: AppraisalTemplateService = Depends(_svc)):
    return [_tpl_out(t, pc, sc) for t, pc, sc in await svc.list_templates()]


@router.post("/appraisal-templates", response_model=TemplateDetailOut, status_code=201)
async def create_template(
    body: TemplateCreate, admin: User = Depends(require_admin), svc: AppraisalTemplateService = Depends(_svc)
):
    return _tree_out(await svc.create_template(body, created_by=admin.user_id))


@router.get("/appraisal-templates/{template_id}", response_model=TemplateDetailOut)
async def get_template(
    template_id: uuid.UUID, _admin: User = Depends(require_admin), svc: AppraisalTemplateService = Depends(_svc)
):
    return _tree_out(await svc.get_detail(template_id))


@router.patch("/appraisal-templates/{template_id}", response_model=TemplateOut)
async def update_template(
    template_id: uuid.UUID,
    body: TemplateUpdate,
    _admin: User = Depends(require_admin),
    svc: AppraisalTemplateService = Depends(_svc),
):
    tpl = await svc.update_template(template_id, body)
    pc, sc = await svc.templates.count_pages_and_sections(template_id)
    return _tpl_out(tpl, pc, sc)


@router.delete("/appraisal-templates/{template_id}", status_code=204)
async def delete_template(
    template_id: uuid.UUID, _admin: User = Depends(require_admin), svc: AppraisalTemplateService = Depends(_svc)
):
    await svc.delete_template(template_id)
    return Response(status_code=204)


@router.post("/appraisal-templates/{template_id}/activate", response_model=TemplateOut)
async def activate_template(
    template_id: uuid.UUID, _admin: User = Depends(require_admin), svc: AppraisalTemplateService = Depends(_svc)
):
    tpl = await svc.activate_template(template_id)
    pc, sc = await svc.templates.count_pages_and_sections(template_id)
    return _tpl_out(tpl, pc, sc)


# ── Page ─────────────────────────────────────────────────────────────────────


@router.post("/appraisal-templates/{template_id}/pages", response_model=PageOut, status_code=201)
async def add_page(
    template_id: uuid.UUID,
    body: PageCreate,
    _admin: User = Depends(require_admin),
    svc: AppraisalTemplateService = Depends(_svc),
):
    return await svc.add_page(template_id, body)


@router.put("/appraisal-templates/{template_id}/pages/order", response_model=list[PageOut])
async def reorder_pages(
    template_id: uuid.UUID,
    body: PageReorder,
    _admin: User = Depends(require_admin),
    svc: AppraisalTemplateService = Depends(_svc),
):
    return await svc.reorder_pages(template_id, body.page_ids)


@router.patch("/appraisal-pages/{page_id}", response_model=PageOut)
async def update_page(
    page_id: uuid.UUID,
    body: PageUpdate,
    _admin: User = Depends(require_admin),
    svc: AppraisalTemplateService = Depends(_svc),
):
    return await svc.update_page(page_id, body)


@router.delete("/appraisal-pages/{page_id}", status_code=204)
async def delete_page(
    page_id: uuid.UUID, _admin: User = Depends(require_admin), svc: AppraisalTemplateService = Depends(_svc)
):
    await svc.delete_page(page_id)
    return Response(status_code=204)


# ── Section ──────────────────────────────────────────────────────────────────


@router.post("/appraisal-pages/{page_id}/sections", response_model=SectionDetailOut, status_code=201)
async def add_section(
    page_id: uuid.UUID,
    body: SectionCreate,
    _admin: User = Depends(require_admin),
    svc: AppraisalTemplateService = Depends(_svc),
):
    return _section_detail_out(await svc.add_section(page_id, body))


@router.put("/appraisal-pages/{page_id}/sections/order", response_model=list[SectionOut])
async def reorder_sections(
    page_id: uuid.UUID,
    body: SectionReorder,
    _admin: User = Depends(require_admin),
    svc: AppraisalTemplateService = Depends(_svc),
):
    return await svc.reorder_sections(page_id, body.section_ids)


@router.patch("/appraisal-sections/{section_id}", response_model=SectionOut)
async def update_section(
    section_id: uuid.UUID,
    body: SectionUpdate,
    _admin: User = Depends(require_admin),
    svc: AppraisalTemplateService = Depends(_svc),
):
    return await svc.update_section(section_id, body)


@router.delete("/appraisal-sections/{section_id}", status_code=204)
async def delete_section(
    section_id: uuid.UUID, _admin: User = Depends(require_admin), svc: AppraisalTemplateService = Depends(_svc)
):
    await svc.delete_section(section_id)
    return Response(status_code=204)


# ── Field ────────────────────────────────────────────────────────────────────


@router.post("/appraisal-sections/{section_id}/fields", response_model=FieldOut, status_code=201)
async def add_field(
    section_id: uuid.UUID,
    body: FieldCreate,
    _admin: User = Depends(require_admin),
    svc: AppraisalTemplateService = Depends(_svc),
):
    return await svc.add_field(section_id, body)


@router.put("/appraisal-sections/{section_id}/fields/order", response_model=list[FieldOut])
async def reorder_fields(
    section_id: uuid.UUID,
    body: FieldReorder,
    _admin: User = Depends(require_admin),
    svc: AppraisalTemplateService = Depends(_svc),
):
    return await svc.reorder_fields(section_id, body.field_ids)


@router.patch("/appraisal-fields/{field_id}", response_model=FieldOut)
async def update_field(
    field_id: uuid.UUID,
    body: FieldUpdate,
    _admin: User = Depends(require_admin),
    svc: AppraisalTemplateService = Depends(_svc),
):
    return await svc.update_field(field_id, body)


@router.delete("/appraisal-fields/{field_id}", status_code=204)
async def delete_field(
    field_id: uuid.UUID, _admin: User = Depends(require_admin), svc: AppraisalTemplateService = Depends(_svc)
):
    await svc.delete_field(field_id)
    return Response(status_code=204)

