"""Repository cho 3 bảng Overview."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import distinct_on

from app.infrastructure.base_repository import BaseRepository
from app.modules.conversation.models import InteractionTurn
from app.modules.overview.models import OverviewTemplate, OverviewTemplateSection, WorkspaceOverviewSection


class OverviewTemplateRepository(BaseRepository[OverviewTemplate]):
    model = OverviewTemplate

    async def get_active(self) -> OverviewTemplate | None:
        return await self.first(where=[OverviewTemplate.is_active.is_(True)])

    async def list_with_section_count(self) -> list[tuple[OverviewTemplate, int]]:
        count = func.count(OverviewTemplateSection.section_id)
        stmt = (
            select(OverviewTemplate, count)
            .outerjoin(OverviewTemplateSection, OverviewTemplateSection.template_id == OverviewTemplate.template_id)
            .group_by(OverviewTemplate.template_id)
            .order_by(OverviewTemplate.is_active.desc(), OverviewTemplate.created_at.desc())
        )
        return [(t, int(n)) for t, n in (await self.session.execute(stmt)).all()]

    async def deactivate_all(self) -> None:
        await self.session.execute(
            update(OverviewTemplate).where(OverviewTemplate.is_active.is_(True)).values(is_active=False)
        )
        await self.session.flush()


class OverviewTemplateSectionRepository(BaseRepository[OverviewTemplateSection]):
    model = OverviewTemplateSection

    async def list_by_template(self, template_id: uuid.UUID) -> list[OverviewTemplateSection]:
        stmt = (
            select(OverviewTemplateSection)
            .where(OverviewTemplateSection.template_id == template_id)
            .order_by(OverviewTemplateSection.position, OverviewTemplateSection.created_at)
        )
        return list((await self.session.scalars(stmt)).all())

    async def list_active(self, template_id: uuid.UUID) -> list[OverviewTemplateSection]:
        stmt = (
            select(OverviewTemplateSection)
            .where(OverviewTemplateSection.template_id == template_id, OverviewTemplateSection.is_active.is_(True))
            .order_by(OverviewTemplateSection.position, OverviewTemplateSection.created_at)
        )
        return list((await self.session.scalars(stmt)).all())

    async def count_by_template(self, template_id: uuid.UUID) -> int:
        return await self.count(where=[OverviewTemplateSection.template_id == template_id])

    async def count_active(self, template_id: uuid.UUID) -> int:
        return await self.count(
            where=[OverviewTemplateSection.template_id == template_id, OverviewTemplateSection.is_active.is_(True)]
        )

    async def next_position(self, template_id: uuid.UUID) -> int:
        mx = await self.session.scalar(
            select(func.max(OverviewTemplateSection.position)).where(OverviewTemplateSection.template_id == template_id)
        )
        return 0 if mx is None else int(mx) + 1


class WorkspaceOverviewSectionRepository(BaseRepository[WorkspaceOverviewSection]):
    model = WorkspaceOverviewSection

    async def has_results_for_section(self, section_id: uuid.UUID) -> bool:
        return await self.exists(where=[WorkspaceOverviewSection.section_id == section_id])

    async def has_results_for_template(self, template_id: uuid.UUID) -> bool:
        stmt = select(
            select(WorkspaceOverviewSection.id)
            .join(OverviewTemplateSection, OverviewTemplateSection.section_id == WorkspaceOverviewSection.section_id)
            .where(OverviewTemplateSection.template_id == template_id)
            .exists()
        )
        return bool(await self.session.scalar(stmt))

    async def has_results_for_workspace(self, workspace_id: uuid.UUID) -> bool:
        return await self.exists(where=[WorkspaceOverviewSection.workspace_id == workspace_id])

    async def latest_by_section(
        self, workspace_id: uuid.UUID, section_ids: list[uuid.UUID] | None = None
    ) -> dict[uuid.UUID, tuple[WorkspaceOverviewSection, InteractionTurn]]:
        """Dòng mới nhất của mỗi section (DISTINCT ON) kèm turn tương ứng; 1 query."""
        stmt = (
            select(WorkspaceOverviewSection, InteractionTurn)
            .join(InteractionTurn, InteractionTurn.turn_id == WorkspaceOverviewSection.turn_id)
            .where(WorkspaceOverviewSection.workspace_id == workspace_id)
            .ext(distinct_on(WorkspaceOverviewSection.section_id))
            .order_by(WorkspaceOverviewSection.section_id, WorkspaceOverviewSection.created_at.desc())
        )
        if section_ids is not None:
            stmt = stmt.where(WorkspaceOverviewSection.section_id.in_(section_ids))
        return {row.section_id: (row, turn) for row, turn in (await self.session.execute(stmt)).all()}
