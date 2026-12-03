"""Nghiệp vụ quản lý template Overview (Admin).

Commit do `get_session` đảm nhiệm; service chỉ flush nên kích hoạt template
(tắt cũ + bật mới) nằm trong cùng một transaction.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError
from app.modules.overview.dtos.overview_admin import (
    SectionCreate,
    SectionUpdate,
    TemplateCreate,
    TemplateUpdate,
)
from app.modules.overview.models import OverviewTemplate, OverviewTemplateSection
from app.modules.overview.repositories.overview_repositories import (
    OverviewTemplateRepository,
    OverviewTemplateSectionRepository,
    WorkspaceOverviewSectionRepository,
)


class OverviewTemplateService:
    def __init__(self, session: AsyncSession):
        self.templates = OverviewTemplateRepository(session)
        self.sections = OverviewTemplateSectionRepository(session)
        self.results = WorkspaceOverviewSectionRepository(session)

    async def _refresh(self, obj):
        """Nạp lại updated_at do DB/trigger đặt (onupdate là SQL expression nên bị expire sau flush)."""
        await self.templates.session.refresh(obj)
        return obj

    # ── Template ─────────────────────────────────────────────────────────────

    async def list_templates(self) -> list[tuple[OverviewTemplate, int]]:
        return await self.templates.list_with_section_count()

    async def get_template(self, template_id: uuid.UUID) -> OverviewTemplate:
        return await self.templates.get_or_raise(template_id)

    async def get_detail(self, template_id: uuid.UUID) -> tuple[OverviewTemplate, list[OverviewTemplateSection]]:
        tpl = await self.templates.get_or_raise(template_id)
        return tpl, await self.sections.list_by_template(template_id)

    async def create_template(self, body: TemplateCreate, *, created_by: uuid.UUID | None = None) -> OverviewTemplate:
        return await self.templates.create(
            name=body.name, description=body.description, is_active=False, created_by=created_by
        )

    async def update_template(self, template_id: uuid.UUID, body: TemplateUpdate) -> OverviewTemplate:
        tpl = await self.templates.get_or_raise(template_id)
        values = body.model_dump(exclude_unset=True)
        if values.get("name") is None:
            values.pop("name", None)
        return await self._refresh(await self.templates.update(tpl, **values)) if values else tpl

    async def delete_template(self, template_id: uuid.UUID) -> None:
        tpl = await self.templates.get_or_raise(template_id)
        if tpl.is_active:
            raise ConflictError("Không thể xóa template đang kích hoạt; hãy kích hoạt template khác trước")
        if await self.results.has_results_for_template(template_id):
            raise ConflictError("Template đã có kết quả overview của hồ sơ nên không thể xóa")
        await self.templates.delete(tpl)

    async def activate_template(self, template_id: uuid.UUID) -> OverviewTemplate:
        tpl = await self.templates.get_or_raise(template_id)
        if tpl.is_active:
            return tpl
        if await self.sections.count_active(template_id) == 0:
            raise BadRequestError("Template chưa có section nào đang bật nên không thể kích hoạt")
        # Tắt template cũ trước (unique partial index chỉ cho 1 dòng active), cùng transaction.
        await self.templates.deactivate_all()
        return await self._refresh(await self.templates.update(tpl, is_active=True))

    # ── Section ──────────────────────────────────────────────────────────────

    async def _get_section(self, section_id: uuid.UUID) -> OverviewTemplateSection:
        return await self.sections.get_or_raise(section_id)

    async def _ensure_active_template_keeps_section(
        self, section: OverviewTemplateSection, *, removing: bool
    ) -> None:
        """Template đang active phải luôn còn ít nhất 1 section bật."""
        if not removing or not section.is_active:
            return
        tpl = await self.templates.get_or_raise(section.template_id)
        if tpl.is_active and await self.sections.count_active(tpl.template_id) <= 1:
            raise ConflictError("Template đang kích hoạt phải còn ít nhất một section đang bật")

    async def add_section(self, template_id: uuid.UUID, body: SectionCreate) -> OverviewTemplateSection:
        await self.templates.get_or_raise(template_id)
        position = await self.sections.next_position(template_id)
        return await self.sections.create(
            template_id=template_id,
            position=position,
            title=body.title,
            prompt=body.prompt,
            width=body.width,
            style=body.style,
            icon=body.icon,
            is_active=True,
        )

    async def update_section(self, section_id: uuid.UUID, body: SectionUpdate) -> OverviewTemplateSection:
        section = await self._get_section(section_id)
        values = body.model_dump(exclude_unset=True)
        for required in ("title", "prompt", "width", "style", "is_active"):
            if required in values and values[required] is None:
                values.pop(required)
        if values.get("is_active") is False:
            await self._ensure_active_template_keeps_section(section, removing=True)
        return await self._refresh(await self.sections.update(section, **values)) if values else section

    async def delete_section(self, section_id: uuid.UUID) -> None:
        section = await self._get_section(section_id)
        if await self.results.has_results_for_section(section_id):
            raise ConflictError("Section đã có kết quả overview; hãy ẩn section (is_active = false) thay vì xóa")
        await self._ensure_active_template_keeps_section(section, removing=True)
        await self.sections.delete(section)

    async def reorder_sections(
        self, template_id: uuid.UUID, section_ids: list[uuid.UUID]
    ) -> list[OverviewTemplateSection]:
        await self.templates.get_or_raise(template_id)
        current = await self.sections.list_by_template(template_id)
        by_id = {s.section_id: s for s in current}
        if len(set(section_ids)) != len(section_ids):
            raise BadRequestError("Danh sách section_id bị trùng")
        if set(section_ids) != set(by_id):
            raise BadRequestError("Danh sách section_id phải gồm đúng tất cả section của template")
        for pos, sid in enumerate(section_ids):
            if by_id[sid].position != pos:
                by_id[sid].position = pos
        await self.sections.session.flush()
        return [await self._refresh(by_id[sid]) for sid in section_ids]



