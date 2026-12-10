"""Repositories cho cấu trúc template thẩm định (bảng 1-4) và kiểm tra tham chiếu (bảng 5-9)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import case, func, select, update

from app.core.exceptions import NotFoundError
from app.infrastructure.base_repository import BaseRepository
from app.modules.appraisal.enums import AppraisalSourceType
from app.modules.appraisal.models import (
    AppraisalBlockEvent,
    AppraisalField,
    AppraisalFieldValue,
    AppraisalGeneration,
    AppraisalPage,
    AppraisalPageVersion,
    AppraisalSection,
    AppraisalTemplate,
    AppraisalWorkspaceTemplate,
)


def _now() -> datetime:
    return datetime.now(UTC)


def _field_order():
    """Sắp xếp field: field thường theo position, COMMENTARY luôn đứng cuối."""
    return (
        case((AppraisalField.source_type == AppraisalSourceType.COMMENTARY.value, 1), else_=0),
        AppraisalField.position,
        AppraisalField.created_at,
    )


class AppraisalTemplateRepository(BaseRepository[AppraisalTemplate]):
    model = AppraisalTemplate

    async def get_live(self, template_id: uuid.UUID) -> AppraisalTemplate | None:
        return await self.first(
            where=[AppraisalTemplate.template_id == template_id, AppraisalTemplate.deleted_at.is_(None)]
        )

    async def get_live_or_raise(self, template_id: uuid.UUID) -> AppraisalTemplate:
        obj = await self.get_live(template_id)
        if obj is None:
            raise NotFoundError("Template thẩm định không tồn tại", details={"id": str(template_id)})
        return obj

    async def get_active(self) -> AppraisalTemplate | None:
        return await self.first(where=[AppraisalTemplate.is_active.is_(True), AppraisalTemplate.deleted_at.is_(None)])

    async def get_live_by_name(self, name: str) -> AppraisalTemplate | None:
        return await self.first(where=[AppraisalTemplate.name == name, AppraisalTemplate.deleted_at.is_(None)])

    async def list_with_counts(self) -> list[tuple[AppraisalTemplate, int, int]]:
        """Danh sách template chưa xóa mềm kèm số trang và số section còn hiệu lực."""
        page_count = func.count(func.distinct(AppraisalPage.page_id))
        section_count = func.count(func.distinct(AppraisalSection.section_id))
        stmt = (
            select(AppraisalTemplate, page_count, section_count)
            .outerjoin(
                AppraisalPage,
                (AppraisalPage.template_id == AppraisalTemplate.template_id) & AppraisalPage.deleted_at.is_(None),
            )
            .outerjoin(
                AppraisalSection,
                (AppraisalSection.page_id == AppraisalPage.page_id) & AppraisalSection.deleted_at.is_(None),
            )
            .where(AppraisalTemplate.deleted_at.is_(None))
            .group_by(AppraisalTemplate.template_id)
            .order_by(AppraisalTemplate.is_active.desc(), AppraisalTemplate.created_at.desc())
        )
        return [(tpl, int(pc), int(sc)) for tpl, pc, sc in (await self.session.execute(stmt)).all()]

    async def count_pages_and_sections(self, template_id: uuid.UUID) -> tuple[int, int]:
        stmt = (
            select(
                func.count(func.distinct(AppraisalPage.page_id)),
                func.count(func.distinct(AppraisalSection.section_id)),
            )
            .select_from(AppraisalPage)
            .outerjoin(
                AppraisalSection,
                (AppraisalSection.page_id == AppraisalPage.page_id) & AppraisalSection.deleted_at.is_(None),
            )
            .where(AppraisalPage.template_id == template_id, AppraisalPage.deleted_at.is_(None))
        )
        pc, sc = (await self.session.execute(stmt)).one()
        return int(pc or 0), int(sc or 0)

    async def deactivate_all(self) -> None:
        await self.session.execute(
            update(AppraisalTemplate).where(AppraisalTemplate.is_active.is_(True)).values(is_active=False)
        )
        await self.session.flush()

    async def is_used(self, template_id: uuid.UUID) -> bool:
        """Template đã dùng: có trong workspace_templates hoặc có bảng bản ghi tham chiếu cấp con."""
        checks = (
            select(AppraisalWorkspaceTemplate.workspace_id).where(
                AppraisalWorkspaceTemplate.template_id == template_id
            ),
            select(AppraisalPageVersion.version_id)
            .join(AppraisalPage, AppraisalPage.page_id == AppraisalPageVersion.page_id)
            .where(AppraisalPage.template_id == template_id),
            select(AppraisalBlockEvent.event_id)
            .join(AppraisalPage, AppraisalPage.page_id == AppraisalBlockEvent.page_id)
            .where(AppraisalPage.template_id == template_id),
            select(AppraisalGeneration.generation_id)
            .join(AppraisalSection, AppraisalSection.section_id == AppraisalGeneration.section_id)
            .join(AppraisalPage, AppraisalPage.page_id == AppraisalSection.page_id)
            .where(AppraisalPage.template_id == template_id),
            select(AppraisalFieldValue.value_id)
            .join(AppraisalField, AppraisalField.field_id == AppraisalFieldValue.field_id)
            .join(AppraisalSection, AppraisalSection.section_id == AppraisalField.section_id)
            .join(AppraisalPage, AppraisalPage.page_id == AppraisalSection.page_id)
            .where(AppraisalPage.template_id == template_id),
        )
        for q in checks:
            if bool(await self.session.scalar(select(q.exists()))):
                return True
        return False

    async def soft_delete(self, tpl: AppraisalTemplate) -> AppraisalTemplate:
        return await self.update(tpl, deleted_at=_now())


class AppraisalPageRepository(BaseRepository[AppraisalPage]):
    model = AppraisalPage

    async def get_live_or_raise(self, page_id: uuid.UUID) -> AppraisalPage:
        stmt = (
            select(AppraisalPage)
            .join(AppraisalTemplate, AppraisalTemplate.template_id == AppraisalPage.template_id)
            .where(
                AppraisalPage.page_id == page_id,
                AppraisalPage.deleted_at.is_(None),
                AppraisalTemplate.deleted_at.is_(None),
            )
            .limit(1)
        )
        obj = await self.session.scalar(stmt)
        if obj is None:
            raise NotFoundError("Trang thẩm định không tồn tại", details={"id": str(page_id)})
        return obj

    async def list_by_template(
        self, template_id: uuid.UUID, *, include_deleted: bool = False
    ) -> list[AppraisalPage]:
        stmt = select(AppraisalPage).where(AppraisalPage.template_id == template_id)
        if not include_deleted:
            stmt = stmt.where(AppraisalPage.deleted_at.is_(None))
        stmt = stmt.order_by(AppraisalPage.position, AppraisalPage.created_at)
        return list((await self.session.scalars(stmt)).all())

    async def next_position(self, template_id: uuid.UUID) -> int:
        mx = await self.session.scalar(
            select(func.max(AppraisalPage.position)).where(
                AppraisalPage.template_id == template_id, AppraisalPage.deleted_at.is_(None)
            )
        )
        return 0 if mx is None else int(mx) + 1

    async def is_used(self, page_id: uuid.UUID) -> bool:
        checks = (
            select(AppraisalPageVersion.version_id).where(AppraisalPageVersion.page_id == page_id),
            select(AppraisalBlockEvent.event_id).where(AppraisalBlockEvent.page_id == page_id),
            select(AppraisalGeneration.generation_id)
            .join(AppraisalSection, AppraisalSection.section_id == AppraisalGeneration.section_id)
            .where(AppraisalSection.page_id == page_id),
            select(AppraisalFieldValue.value_id)
            .join(AppraisalField, AppraisalField.field_id == AppraisalFieldValue.field_id)
            .join(AppraisalSection, AppraisalSection.section_id == AppraisalField.section_id)
            .where(AppraisalSection.page_id == page_id),
            select(AppraisalBlockEvent.event_id)
            .join(AppraisalField, AppraisalField.field_id == AppraisalBlockEvent.field_id)
            .join(AppraisalSection, AppraisalSection.section_id == AppraisalField.section_id)
            .where(AppraisalSection.page_id == page_id),
        )
        for q in checks:
            if bool(await self.session.scalar(select(q.exists()))):
                return True
        return False

    async def soft_delete(self, page: AppraisalPage) -> AppraisalPage:
        return await self.update(page, deleted_at=_now())


class AppraisalSectionRepository(BaseRepository[AppraisalSection]):
    model = AppraisalSection

    async def get_live_or_raise(self, section_id: uuid.UUID) -> AppraisalSection:
        stmt = (
            select(AppraisalSection)
            .join(AppraisalPage, AppraisalPage.page_id == AppraisalSection.page_id)
            .join(AppraisalTemplate, AppraisalTemplate.template_id == AppraisalPage.template_id)
            .where(
                AppraisalSection.section_id == section_id,
                AppraisalSection.deleted_at.is_(None),
                AppraisalPage.deleted_at.is_(None),
                AppraisalTemplate.deleted_at.is_(None),
            )
            .limit(1)
        )
        obj = await self.session.scalar(stmt)
        if obj is None:
            raise NotFoundError("Section thẩm định không tồn tại", details={"id": str(section_id)})
        return obj

    async def list_by_page(self, page_id: uuid.UUID, *, include_deleted: bool = False) -> list[AppraisalSection]:
        stmt = select(AppraisalSection).where(AppraisalSection.page_id == page_id)
        if not include_deleted:
            stmt = stmt.where(AppraisalSection.deleted_at.is_(None))
        stmt = stmt.order_by(AppraisalSection.position, AppraisalSection.created_at)
        return list((await self.session.scalars(stmt)).all())

    async def list_by_pages(
        self, page_ids: list[uuid.UUID], *, include_deleted: bool = False
    ) -> list[AppraisalSection]:
        if not page_ids:
            return []
        stmt = select(AppraisalSection).where(AppraisalSection.page_id.in_(page_ids))
        if not include_deleted:
            stmt = stmt.where(AppraisalSection.deleted_at.is_(None))
        stmt = stmt.order_by(AppraisalSection.position, AppraisalSection.created_at)
        return list((await self.session.scalars(stmt)).all())

    async def next_position(self, page_id: uuid.UUID) -> int:
        mx = await self.session.scalar(
            select(func.max(AppraisalSection.position)).where(
                AppraisalSection.page_id == page_id, AppraisalSection.deleted_at.is_(None)
            )
        )
        return 0 if mx is None else int(mx) + 1

    async def is_used(self, section_id: uuid.UUID) -> bool:
        checks = (
            select(AppraisalGeneration.generation_id).where(AppraisalGeneration.section_id == section_id),
            select(AppraisalFieldValue.value_id)
            .join(AppraisalField, AppraisalField.field_id == AppraisalFieldValue.field_id)
            .where(AppraisalField.section_id == section_id),
            select(AppraisalBlockEvent.event_id)
            .join(AppraisalField, AppraisalField.field_id == AppraisalBlockEvent.field_id)
            .where(AppraisalField.section_id == section_id),
        )
        for q in checks:
            if bool(await self.session.scalar(select(q.exists()))):
                return True
        return False

    async def soft_delete(self, section: AppraisalSection) -> AppraisalSection:
        return await self.update(section, deleted_at=_now())


class AppraisalFieldRepository(BaseRepository[AppraisalField]):
    model = AppraisalField

    async def get_live_or_raise(self, field_id: uuid.UUID) -> AppraisalField:
        stmt = (
            select(AppraisalField)
            .join(AppraisalSection, AppraisalSection.section_id == AppraisalField.section_id)
            .join(AppraisalPage, AppraisalPage.page_id == AppraisalSection.page_id)
            .join(AppraisalTemplate, AppraisalTemplate.template_id == AppraisalPage.template_id)
            .where(
                AppraisalField.field_id == field_id,
                AppraisalField.deleted_at.is_(None),
                AppraisalSection.deleted_at.is_(None),
                AppraisalPage.deleted_at.is_(None),
                AppraisalTemplate.deleted_at.is_(None),
            )
            .limit(1)
        )
        obj = await self.session.scalar(stmt)
        if obj is None:
            raise NotFoundError("Field thẩm định không tồn tại", details={"id": str(field_id)})
        return obj

    async def list_by_section(
        self, section_id: uuid.UUID, *, include_deleted: bool = False
    ) -> list[AppraisalField]:
        stmt = select(AppraisalField).where(AppraisalField.section_id == section_id)
        if not include_deleted:
            stmt = stmt.where(AppraisalField.deleted_at.is_(None))
        stmt = stmt.order_by(*_field_order())
        return list((await self.session.scalars(stmt)).all())

    async def list_by_sections(
        self, section_ids: list[uuid.UUID], *, include_deleted: bool = False
    ) -> list[AppraisalField]:
        if not section_ids:
            return []
        stmt = select(AppraisalField).where(AppraisalField.section_id.in_(section_ids))
        if not include_deleted:
            stmt = stmt.where(AppraisalField.deleted_at.is_(None))
        stmt = stmt.order_by(*_field_order())
        return list((await self.session.scalars(stmt)).all())

    async def exists_live_code(
        self, section_id: uuid.UUID, code: str, *, exclude_field_id: uuid.UUID | None = None
    ) -> bool:
        where = [
            AppraisalField.section_id == section_id,
            AppraisalField.code == code,
            AppraisalField.deleted_at.is_(None),
        ]
        if exclude_field_id is not None:
            where.append(AppraisalField.field_id != exclude_field_id)
        return await self.exists(where=where)

    async def next_position(self, section_id: uuid.UUID) -> int:
        mx = await self.session.scalar(
            select(func.max(AppraisalField.position)).where(
                AppraisalField.section_id == section_id,
                AppraisalField.deleted_at.is_(None),
                AppraisalField.source_type != AppraisalSourceType.COMMENTARY.value,
            )
        )
        return 0 if mx is None else int(mx) + 1

    async def is_used(self, field_id: uuid.UUID) -> bool:
        checks = (
            select(AppraisalFieldValue.value_id).where(AppraisalFieldValue.field_id == field_id),
            select(AppraisalBlockEvent.event_id).where(AppraisalBlockEvent.field_id == field_id),
        )
        for q in checks:
            if bool(await self.session.scalar(select(q.exists()))):
                return True
        return False

    async def soft_delete(self, field: AppraisalField) -> AppraisalField:
        return await self.update(field, deleted_at=_now())

