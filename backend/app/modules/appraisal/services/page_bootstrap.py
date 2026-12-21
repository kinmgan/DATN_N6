"""Khởi tạo trang thẩm định của hồ sơ và xếp hàng sinh khi hồ sơ READY (mục 3.4 của đặc tả)."""

from __future__ import annotations

import logging
import uuid

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import AssignmentStatus, WorkspaceStatus
from app.infrastructure.database import session_scope
from app.modules.appraisal.enums import AppraisalShowCondition
from app.modules.appraisal.models.records import AppraisalGeneration, AppraisalPageVersion
from app.modules.appraisal.models.template import (
    AppraisalPage,
    AppraisalSection,
    AppraisalTemplate,
    AppraisalWorkspaceTemplate,
)
from app.modules.credit.models import CreditApplication
from app.modules.workspace.models import Workspace, WorkspaceAssignment

logger = logging.getLogger(__name__)


async def lock_workspace_appraisal(session: AsyncSession, workspace_id: uuid.UUID) -> None:
    """Khóa advisory theo hồ sơ, giữ tới hết transaction (tránh hai worker tạo trùng trang / thread)."""
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": f"appraisal:{workspace_id}"}
    )


def initial_page_doc(sections: list[AppraisalSection]) -> dict:
    """Tài liệu phiên bản 1: chỉ gồm khối AI theo thứ tự template (blockId = section_id)."""
    return {
        "type": "doc",
        "content": [
            {
                "type": "appraisalSection",
                "attrs": {
                    "blockId": str(s.section_id),
                    "sectionId": str(s.section_id),
                    "hidden": False,
                },
            }
            for s in sections
        ],
    }


async def list_workspace_sections(
    session: AsyncSession, workspace_id: uuid.UUID
) -> list[tuple[AppraisalPage, AppraisalSection]]:
    """Section còn hiệu lực của template mà hồ sơ đang dùng, đã lọc `show_condition`, theo thứ tự trang/section."""
    binding = await session.get(AppraisalWorkspaceTemplate, workspace_id)
    if binding is None:
        return []
    has_collateral = await session.scalar(
        select(CreditApplication.has_collateral)
        .join(Workspace, Workspace.credit_application_id == CreditApplication.application_id)
        .where(Workspace.workspace_id == workspace_id)
    )
    rows = (
        await session.execute(
            select(AppraisalPage, AppraisalSection)
            .join(AppraisalSection, AppraisalSection.page_id == AppraisalPage.page_id)
            .where(
                AppraisalPage.template_id == binding.template_id,
                AppraisalPage.deleted_at.is_(None),
                AppraisalSection.deleted_at.is_(None),
            )
            .order_by(AppraisalPage.position, AppraisalPage.page_id, AppraisalSection.position)
        )
    ).all()
    return [
        (page, section)
        for page, section in rows
        if page.show_condition != AppraisalShowCondition.HAS_COLLATERAL or has_collateral
    ]


async def ensure_workspace_pages(session: AsyncSession, workspace_id: uuid.UUID) -> uuid.UUID | None:
    """Gắn template đang kích hoạt cho hồ sơ (một lần) và tạo phiên bản 1 cho trang chưa có.

    Trả `template_id` của hồ sơ, hoặc None khi chưa có template kích hoạt. Gọi lại nhiều lần an toàn.
    """
    await lock_workspace_appraisal(session, workspace_id)
    binding = await session.get(AppraisalWorkspaceTemplate, workspace_id)
    if binding is None:
        template_id = await session.scalar(
            select(AppraisalTemplate.template_id).where(
                AppraisalTemplate.is_active.is_(True), AppraisalTemplate.deleted_at.is_(None)
            )
        )
        if template_id is None:
            return None
        binding = AppraisalWorkspaceTemplate(workspace_id=workspace_id, template_id=template_id)
        session.add(binding)
        await session.flush()

    pages: dict[uuid.UUID, list[AppraisalSection]] = {}
    for page, section in await list_workspace_sections(session, workspace_id):
        pages.setdefault(page.page_id, []).append(section)
    existing = set(
        (
            await session.scalars(
                select(AppraisalPageVersion.page_id).where(AppraisalPageVersion.workspace_id == workspace_id)
            )
        ).all()
    )
    for page_id, sections in pages.items():
        if page_id not in existing:
            session.add(
                AppraisalPageVersion(
                    workspace_id=workspace_id, page_id=page_id, version_no=1, doc=initial_page_doc(sections)
                )
            )
    await session.flush()
    return binding.template_id


async def pick_actor_user_id(session: AsyncSession, workspace_id: uuid.UUID) -> uuid.UUID | None:
    """Chuyên viên đang ASSIGNED; không có thì admin đã phân công (bản mới nhất); không có thì None."""
    base = (
        select(WorkspaceAssignment)
        .where(WorkspaceAssignment.workspace_id == workspace_id)
        .order_by(WorkspaceAssignment.assigned_at.desc())
        .limit(1)
    )
    assigned = await session.scalar(base.where(WorkspaceAssignment.status == AssignmentStatus.ASSIGNED))
    if assigned is not None:
        return assigned.analyst_id
    any_assignment = await session.scalar(base)
    return any_assignment.admin_id if any_assignment is not None else None


async def enqueue_appraisal_on_ready(workspace_id: uuid.UUID) -> bool:
    """Gọi SAU khi transaction CREATED -> READY đã commit. Không bao giờ ném lỗi (chỉ log).

    Tạo trang, rồi xếp hàng MỖI SECTION MỘT JOB (một job sinh cả hồ sơ sẽ vượt `worker_job_timeout`
    và chặn việc nạp tài liệu). Chỉ xếp hàng pha đầu (section sàng lọc); các pha sau do `advance_phases`
    xếp khi pha trước xong (`services/flow.py`). Bỏ qua khi hồ sơ đã có lần sinh nào hoặc không chọn được
    người thực hiện.
    """
    # Import muộn: page_read_service import module này
    from app.modules.appraisal.services.flow import build_plan, enqueue_sections, plan_next
    from app.modules.appraisal.services.page_read_service import AppraisalPageReadService

    try:
        async with session_scope() as session:
            ws = await session.get(Workspace, workspace_id)
            if ws is None or ws.status != WorkspaceStatus.READY:
                return False
            if await ensure_workspace_pages(session, workspace_id) is None:
                return False
            generated = await session.scalar(
                select(AppraisalGeneration.generation_id)
                .where(AppraisalGeneration.workspace_id == workspace_id)
                .limit(1)
            )
            if generated is not None:
                return False
            user_id = await pick_actor_user_id(session, workspace_id)
            if user_id is None:
                logger.info("appraisal_on_ready_skipped_no_assignee", extra={"workspace_id": str(workspace_id)})
                return False
            pages, sections = await AppraisalPageReadService(session).flow_inputs(workspace_id)
            plan = build_plan(pages, sections)
            section_ids = plan_next(sections, plan.phases, plan.screening_result)
        await enqueue_sections(workspace_id, section_ids, user_id=user_id)
        logger.info(
            "appraisal_on_ready_enqueued",
            extra={"workspace_id": str(workspace_id), "sections": len(section_ids)},
        )
        return bool(section_ids)
    except Exception as e:  # noqa: BLE001 - lỗi trang thẩm định không được làm hỏng luồng đồng bộ tài liệu
        logger.warning("appraisal_on_ready_failed", extra={"workspace_id": str(workspace_id), "error": str(e)})
        return False
