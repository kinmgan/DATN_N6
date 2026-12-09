"""Thao tác ghi trang thẩm định của chuyên viên: lưu trang (gộp), sinh lại, làm mới, vô hiệu hóa, lịch sử."""

from __future__ import annotations

import time
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import FeedbackReason, TurnStatus
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError, UnprocessableError
from app.infrastructure.redis import enqueue_job_payload
from app.modules.appraisal.dtos.appraisal_page import DisabledInfo
from app.modules.appraisal.dtos.appraisal_page_write import (
    FieldStateOut,
    HistoryEventOut,
    RefreshOut,
    SavePageOut,
)
from app.modules.appraisal.enums import AppraisalAction, AppraisalActorType
from app.modules.appraisal.models.records import AppraisalBlockEvent, AppraisalPageVersion
from app.modules.appraisal.models.template import (
    AppraisalField,
    AppraisalPage,
    AppraisalSection,
    AppraisalWorkspaceTemplate,
)
from app.modules.appraisal.services.generation_service import is_turn_stuck, latest_generation
from app.modules.appraisal.services.page_bootstrap import ensure_workspace_pages, list_workspace_sections
from app.modules.appraisal.services.page_merge import DocError, merge, validate_doc
from app.modules.appraisal.services.page_read_service import AppraisalPageReadService
from app.modules.conversation.services.intent_gate_service import IntentGateService
from app.modules.identity.models import User
from app.workers.schemas import GenerateAppraisalPayload

MANUAL_JOB_WINDOW_SECONDS = 10  # chặn bấm đúp nhưng vẫn cho sinh lại sau đó


def _job_key(user_id: uuid.UUID) -> str:
    return f"manual:{user_id}:{int(time.time()) // MANUAL_JOB_WINDOW_SECONDS}"


class AppraisalPageWriteService:
    def __init__(self, session: AsyncSession, *, intent_gate: IntentGateService | None = None) -> None:
        self.session = session
        self._intent_gate = intent_gate

    @property
    def intent_gate(self) -> IntentGateService:
        if self._intent_gate is None:
            self._intent_gate = IntentGateService()
        return self._intent_gate

    # ── Lưu trang ────────────────────────────────────────────────────────────

    async def save_page(
        self,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        page_id: uuid.UUID,
        base_version_no: int,
        doc: dict[str, Any],
    ) -> SavePageOut:
        await ensure_workspace_pages(self.session, workspace_id)
        active = await list_workspace_sections(self.session, workspace_id)
        if not any(p.page_id == page_id for p, _ in active):
            raise NotFoundError("Trang không tồn tại")
        active_ids = [str(sec.section_id) for p, sec in active if p.page_id == page_id]
        all_sections = (
            await self.session.scalars(select(AppraisalSection).where(AppraisalSection.page_id == page_id))
        ).all()
        removable = [str(s.section_id) for s in all_sections if s.deleted_at is not None]

        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
            {"key": f"appraisal-page:{workspace_id}:{page_id}"},
        )
        versions = (
            await self.session.scalars(
                select(AppraisalPageVersion)
                .where(AppraisalPageVersion.workspace_id == workspace_id, AppraisalPageVersion.page_id == page_id)
                .order_by(AppraisalPageVersion.version_no.desc())
            )
        ).all()
        if not versions:
            raise NotFoundError("Trang chưa được khởi tạo")
        latest = versions[0]
        base = next((v for v in versions if v.version_no == base_version_no), None)
        if base is None:
            raise BadRequestError("Phiên bản gốc không tồn tại")
        try:
            validate_doc(doc, section_ids=[str(s.section_id) for s in all_sections])
        except DocError as e:
            raise UnprocessableError(str(e)) from e

        new_version_no = latest.version_no + 1
        result = merge(
            base.doc,
            latest.doc,
            doc,
            active_section_ids=active_ids,
            removable_section_ids=removable,
            mine_user_id=str(user_id),
            theirs_user_id=str(latest.saved_by) if latest.saved_by else None,
            theirs_version_no=latest.version_no,
            new_version_no=new_version_no,
        )
        if not result.events and result.doc == latest.doc:
            return SavePageOut(version_no=latest.version_no, doc=latest.doc)

        version = AppraisalPageVersion(
            workspace_id=workspace_id,
            page_id=page_id,
            version_no=new_version_no,
            doc=result.doc,
            base_version_no=base_version_no,
            saved_by=user_id,
        )
        self.session.add(version)
        await self.session.flush()
        for ev in result.events:
            self.session.add(
                AppraisalBlockEvent(
                    workspace_id=workspace_id,
                    page_id=page_id,
                    block_id=ev.block_id,
                    actor_type=AppraisalActorType.USER,
                    user_id=user_id,
                    action=ev.action,
                    page_version_id=version.version_id,
                    content=ev.content,
                )
            )
        await self.session.flush()
        return SavePageOut(
            version_no=new_version_no,
            doc=result.doc,
            conflict_block_ids=result.conflict_block_ids,
            changed_block_ids=result.changed_block_ids,
        )

    # ── Sinh lại ─────────────────────────────────────────────────────────────

    async def _is_generating(self, workspace_id: uuid.UUID, section_id: uuid.UUID) -> bool:
        latest = await latest_generation(self.session, workspace_id, section_id)
        if latest is None or latest[1] is None:
            return False
        turn = latest[1]
        return turn.status == TurnStatus.PROCESSING and not is_turn_stuck(turn)

    async def request_generation(
        self, workspace_id: uuid.UUID, user_id: uuid.UUID, section_id: uuid.UUID, hint: str | None
    ) -> None:
        await ensure_workspace_pages(self.session, workspace_id)
        located = next(
            (s for _, s in await list_workspace_sections(self.session, workspace_id) if s.section_id == section_id),
            None,
        )
        if located is None:
            raise NotFoundError("Section không tồn tại")
        if await self._is_generating(workspace_id, section_id):
            raise ConflictError("Section đang được sinh")
        if hint and hint.strip():
            decision = await self.intent_gate.classify(base_messages=[{"role": "user", "content": hint.strip()}])
            if decision.intent == "OUT_OF_SCOPE":
                raise UnprocessableError("Chỉ dẫn nằm ngoài phạm vi thẩm định hồ sơ")
        await enqueue_job_payload(
            GenerateAppraisalPayload(
                workspace_id=workspace_id,
                section_id=section_id,
                user_id=user_id,
                requested_by=user_id,
                hint=hint,
                job_key=_job_key(user_id),
            )
        )

    async def refresh_page(self, workspace_id: uuid.UUID, user_id: uuid.UUID, page_id: uuid.UUID) -> RefreshOut:
        await ensure_workspace_pages(self.session, workspace_id)
        views = await AppraisalPageReadService(self.session).page_section_views(workspace_id, page_id)
        if not views:
            raise NotFoundError("Trang không tồn tại")
        out = RefreshOut()
        for section_id, view in views.items():
            if "STALE" not in view.labels:
                continue
            if view.status == "GENERATING":
                out.skipped.append(section_id)
                continue
            await enqueue_job_payload(
                GenerateAppraisalPayload(
                    workspace_id=workspace_id,
                    section_id=section_id,
                    user_id=user_id,
                    requested_by=user_id,
                    job_key=_job_key(user_id),
                )
            )
            out.accepted.append(section_id)
        return out

    # ── Vô hiệu hóa ──────────────────────────────────────────────────────────

    async def _locate_field(
        self, workspace_id: uuid.UUID, field_id: uuid.UUID
    ) -> tuple[AppraisalField, AppraisalSection, AppraisalPage]:
        await ensure_workspace_pages(self.session, workspace_id)
        row = (
            await self.session.execute(
                select(AppraisalField, AppraisalSection, AppraisalPage)
                .join(AppraisalSection, AppraisalSection.section_id == AppraisalField.section_id)
                .join(AppraisalPage, AppraisalPage.page_id == AppraisalSection.page_id)
                .join(AppraisalWorkspaceTemplate, AppraisalWorkspaceTemplate.template_id == AppraisalPage.template_id)
                .where(AppraisalField.field_id == field_id, AppraisalWorkspaceTemplate.workspace_id == workspace_id)
            )
        ).first()
        if row is None:
            raise NotFoundError("Field không tồn tại")
        return row[0], row[1], row[2]

    async def _field_state(self, workspace_id: uuid.UUID, field_id: uuid.UUID) -> DisabledInfo | None:
        row = (
            await self.session.execute(
                select(AppraisalBlockEvent, User.username)
                .outerjoin(User, User.user_id == AppraisalBlockEvent.user_id)
                .where(
                    AppraisalBlockEvent.workspace_id == workspace_id,
                    AppraisalBlockEvent.field_id == field_id,
                    AppraisalBlockEvent.action.in_([AppraisalAction.DISABLE, AppraisalAction.ENABLE]),
                )
                .order_by(AppraisalBlockEvent.created_at.desc(), AppraisalBlockEvent.event_id)
                .limit(1)
            )
        ).first()
        if row is None or row[0].action != AppraisalAction.DISABLE or row[0].user_id is None:
            return None
        event, username = row
        return DisabledInfo(
            by=event.user_id,
            by_name=username,
            at=event.created_at,
            reasons=list(event.reasons or []),
            comment=event.comment,
        )

    async def _set_field_state(
        self,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        field_id: uuid.UUID,
        *,
        disable: bool,
        reasons: list[FeedbackReason] | None,
        comment: str | None,
    ) -> FieldStateOut:
        _, section, page = await self._locate_field(workspace_id, field_id)
        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": f"appraisal-field:{workspace_id}:{field_id}"}
        )
        current = await self._field_state(workspace_id, field_id)
        if disable and current is not None:
            raise ConflictError("Field đã bị vô hiệu hóa")
        if not disable and current is None:
            raise ConflictError("Field chưa bị vô hiệu hóa")
        self.session.add(
            AppraisalBlockEvent(
                workspace_id=workspace_id,
                page_id=page.page_id,
                block_id=str(section.section_id),
                field_id=field_id,
                actor_type=AppraisalActorType.USER,
                user_id=user_id,
                action=AppraisalAction.DISABLE if disable else AppraisalAction.ENABLE,
                reasons=reasons if disable else None,
                comment=(comment.strip() or None) if comment else None,
            )
        )
        await self.session.flush()
        return FieldStateOut(field_id=field_id, disabled=await self._field_state(workspace_id, field_id))

    async def disable_field(
        self, workspace_id: uuid.UUID, user_id: uuid.UUID, field_id: uuid.UUID, reasons: list[FeedbackReason], comment: str
    ) -> FieldStateOut:
        return await self._set_field_state(
            workspace_id, user_id, field_id, disable=True, reasons=reasons, comment=comment
        )

    async def enable_field(
        self, workspace_id: uuid.UUID, user_id: uuid.UUID, field_id: uuid.UUID, comment: str | None
    ) -> FieldStateOut:
        return await self._set_field_state(
            workspace_id, user_id, field_id, disable=False, reasons=None, comment=comment
        )

    # ── Lịch sử ──────────────────────────────────────────────────────────────

    async def list_history(
        self,
        workspace_id: uuid.UUID,
        *,
        page_id: uuid.UUID | None,
        block_id: str | None,
        user_id: uuid.UUID | None,
        before: datetime | None,
        limit: int,
    ) -> list[HistoryEventOut]:
        stmt = (
            select(AppraisalBlockEvent, User.username)
            .outerjoin(User, User.user_id == AppraisalBlockEvent.user_id)
            .where(AppraisalBlockEvent.workspace_id == workspace_id)
        )
        if page_id is not None:
            stmt = stmt.where(AppraisalBlockEvent.page_id == page_id)
        if block_id is not None:
            stmt = stmt.where(AppraisalBlockEvent.block_id == block_id)
        if user_id is not None:
            stmt = stmt.where(AppraisalBlockEvent.user_id == user_id)
        if before is not None:
            stmt = stmt.where(AppraisalBlockEvent.created_at < before)
        rows = (
            await self.session.execute(
                stmt.order_by(AppraisalBlockEvent.created_at.desc(), AppraisalBlockEvent.event_id).limit(limit)
            )
        ).all()
        return [
            HistoryEventOut(
                event_id=e.event_id,
                page_id=e.page_id,
                block_id=e.block_id,
                field_id=e.field_id,
                actor_type=e.actor_type,
                user_id=e.user_id,
                user_name=name,
                action=e.action,
                generation_id=e.generation_id,
                page_version_id=e.page_version_id,
                content=e.content,
                reasons=list(e.reasons) if e.reasons else None,
                comment=e.comment,
                created_at=e.created_at,
            )
            for e, name in rows
        ]
