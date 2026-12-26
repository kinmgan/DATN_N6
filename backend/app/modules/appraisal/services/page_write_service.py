"""Thao tác ghi trang thẩm định của chuyên viên: lưu trang (gộp), sinh lại, làm mới, vô hiệu hóa, lịch sử."""

from __future__ import annotations

import time
import uuid
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import FeedbackReason, TurnStatus
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError, UnprocessableError
from app.infrastructure.redis import enqueue_job_payload
from app.modules.appraisal.dtos.appraisal_page_write import (
    ConflictOut,
    FieldOverrideOut,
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
from app.modules.appraisal.services.flow import (
    build_plan,
    enqueue_sections,
    is_verdict_field,
    locked_reason,
    plan_next,
    verdict_kind,
)
from app.modules.appraisal.services.generation_service import is_turn_stuck, latest_generation
from app.modules.appraisal.services.page_bootstrap import ensure_workspace_pages, list_workspace_sections
from app.modules.appraisal.services.page_merge import (
    Choice,
    ConflictSpec,
    DocError,
    canonical_doc,
    merge,
    same_block,
    validate_doc,
)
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
        *,
        resolutions: Mapping[str, Choice] | None = None,
        resolved_version_no: int | None = None,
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
        # Chỉ cần bản mới nhất và bản gốc của client để gộp, không tải cả lịch sử
        of_page = select(AppraisalPageVersion).where(
            AppraisalPageVersion.workspace_id == workspace_id, AppraisalPageVersion.page_id == page_id
        )
        latest = await self.session.scalar(of_page.order_by(AppraisalPageVersion.version_no.desc()).limit(1))
        if latest is None:
            raise NotFoundError("Trang chưa được khởi tạo")
        base = (
            latest
            if latest.version_no == base_version_no
            else await self.session.scalar(of_page.where(AppraisalPageVersion.version_no == base_version_no))
        )
        if base is None:
            raise BadRequestError("Phiên bản gốc không tồn tại")
        try:
            validate_doc(doc, section_ids=[str(s.section_id) for s in all_sections])
        except DocError as e:
            raise UnprocessableError(str(e)) from e

        # Lựa chọn chỉ áp dụng cho khối mà bên kia chưa đổi thêm kể từ lúc người lưu xem; khối đã đổi thì hỏi lại
        choices: dict[str, Choice] = {}
        if resolutions and resolved_version_no is not None:
            seen = (
                latest
                if latest.version_no == resolved_version_no
                else await self.session.scalar(of_page.where(AppraisalPageVersion.version_no == resolved_version_no))
            )
            if seen is not None:
                choices = {bid: c for bid, c in resolutions.items() if same_block(seen.doc, latest.doc, bid)}

        new_version_no = latest.version_no + 1
        result = merge(
            base.doc,
            latest.doc,
            doc,
            active_section_ids=active_ids,
            removable_section_ids=removable,
            resolutions=choices,
        )
        if result.conflicts:
            return SavePageOut(
                saved=False,
                version_no=latest.version_no,
                doc=latest.doc,
                conflicts=await self._describe_conflicts(workspace_id, page_id, base.version_no, result.conflicts),
            )
        if not result.events and result.doc == canonical_doc(latest.doc):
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
            changed_block_ids=result.changed_block_ids,
        )

    async def _describe_conflicts(
        self, workspace_id: uuid.UUID, page_id: uuid.UUID, base_version_no: int, conflicts: Sequence[ConflictSpec]
    ) -> list[ConflictOut]:
        """Kèm tên và thời điểm của người thực sự đổi từng khối kể từ bản gốc (không hẳn là người lưu gần nhất)."""
        after_base = (
            AppraisalPageVersion.workspace_id == workspace_id,
            AppraisalPageVersion.page_id == page_id,
            AppraisalPageVersion.version_no > base_version_no,
        )
        out: list[ConflictOut] = []
        for item in conflicts:
            if item.theirs is None:  # xóa khối không có sự kiện: tìm phiên bản đầu tiên vắng khối
                has_block = AppraisalPageVersion.doc.contains({"content": [{"attrs": {"blockId": item.block_id}}]})
                stmt = (
                    select(AppraisalPageVersion.saved_by, User.username, AppraisalPageVersion.saved_at)
                    .outerjoin(User, User.user_id == AppraisalPageVersion.saved_by)
                    .where(*after_base, ~has_block)
                    .order_by(AppraisalPageVersion.version_no)
                )
            else:
                stmt = (
                    select(AppraisalBlockEvent.user_id, User.username, AppraisalBlockEvent.created_at)
                    .join(AppraisalPageVersion, AppraisalPageVersion.version_id == AppraisalBlockEvent.page_version_id)
                    .outerjoin(User, User.user_id == AppraisalBlockEvent.user_id)
                    .where(
                        *after_base,
                        AppraisalBlockEvent.block_id == item.block_id,
                        AppraisalBlockEvent.action != AppraisalAction.MOVE,
                    )
                    .order_by(AppraisalPageVersion.version_no.desc())
                )
            who = (await self.session.execute(stmt.limit(1))).first()
            out.append(
                ConflictOut(
                    block_id=item.block_id,
                    mine=item.mine,
                    theirs=item.theirs,
                    theirs_user_id=who[0] if who else None,
                    theirs_user_name=who[1] if who else None,
                    theirs_at=who[2] if who else None,
                )
            )
        return out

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
        pages, sections = await AppraisalPageReadService(self.session).flow_inputs(workspace_id)
        reason = locked_reason(build_plan(pages, sections), section_id)
        if reason is not None:
            raise ConflictError(reason)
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

    async def generate_pending(self, workspace_id: uuid.UUID, user_id: uuid.UUID) -> list[uuid.UUID]:
        """Sinh các section chưa có lần sinh nào của những giai đoạn đã mở (hồ sơ cũ, hoặc worker không kịp chuyển
        giai đoạn). Lần sinh lưu `requested_by` = người bấm."""
        await ensure_workspace_pages(self.session, workspace_id)
        pages, sections = await AppraisalPageReadService(self.session).flow_inputs(workspace_id)
        section_ids = plan_next(build_plan(pages, sections), sections)
        if not section_ids:
            raise ConflictError("Không còn mục nào chờ sinh ở các giai đoạn đang mở")
        await enqueue_sections(workspace_id, section_ids, user_id=user_id, requested_by=user_id)
        return section_ids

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

    async def _lock_field(self, workspace_id: uuid.UUID, field_id: uuid.UUID) -> None:
        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": f"appraisal-field:{workspace_id}:{field_id}"}
        )

    async def disable_field(
        self,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        field_id: uuid.UUID,
        *,
        generation_id: uuid.UUID | None,
        reasons: list[FeedbackReason],
        comment: str,
    ) -> FieldStateOut:
        """Tắt field cho lần sinh đang hiển thị; section chưa có kết quả thì tắt cho cả hồ sơ (generation_id trống)."""
        _, section, page = await self._locate_field(workspace_id, field_id)
        await self._lock_field(workspace_id, field_id)
        reader = AppraisalPageReadService(self.session)
        shown_id, state = await reader.field_disabled_state(workspace_id, section.section_id, field_id)
        if generation_id != shown_id:
            raise ConflictError("Mục vừa có kết quả mới, vui lòng tải lại trang rồi kiểm tra lại")
        if state.current is not None:
            raise ConflictError("Field đã bị vô hiệu hóa")
        self.session.add(
            AppraisalBlockEvent(
                workspace_id=workspace_id,
                page_id=page.page_id,
                block_id=str(section.section_id),
                field_id=field_id,
                actor_type=AppraisalActorType.USER,
                user_id=user_id,
                action=AppraisalAction.DISABLE,
                generation_id=shown_id,
                reasons=reasons,
                comment=comment.strip(),
            )
        )
        await self.session.flush()
        _, state = await reader.field_disabled_state(workspace_id, section.section_id, field_id)
        return FieldStateOut(field_id=field_id, disabled=state.current)

    async def enable_field(
        self, workspace_id: uuid.UUID, user_id: uuid.UUID, field_id: uuid.UUID, comment: str | None
    ) -> FieldStateOut:
        _, section, page = await self._locate_field(workspace_id, field_id)
        await self._lock_field(workspace_id, field_id)
        _, state = await AppraisalPageReadService(self.session).field_disabled_state(
            workspace_id, section.section_id, field_id
        )
        if state.current is None:
            raise ConflictError("Field chưa bị vô hiệu hóa")
        self.session.add(
            AppraisalBlockEvent(
                workspace_id=workspace_id,
                page_id=page.page_id,
                block_id=str(section.section_id),
                field_id=field_id,
                actor_type=AppraisalActorType.USER,
                user_id=user_id,
                action=AppraisalAction.ENABLE,
                generation_id=state.scope,  # cùng phạm vi với sự kiện vô hiệu hóa đang có hiệu lực
                comment=(comment.strip() or None) if comment else None,
            )
        )
        await self.session.flush()
        return FieldStateOut(field_id=field_id, disabled=None)

    async def override_field(
        self,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        field_id: uuid.UUID,
        *,
        generation_id: uuid.UUID | None,
        value_text: str | None,
        comment: str | None,
    ) -> FieldOverrideOut:
        """Ghi đè giá trị ô kết luận dạng CHOICE (Đạt / Cần làm rõ / Không đạt) hoặc hoàn tác về kết quả AI."""
        field, section, page = await self._locate_field(workspace_id, field_id)
        if not is_verdict_field(field) or verdict_kind(field) != "CHOICE" or not field.options:
            raise BadRequestError("Chỉ hỗ trợ đổi đánh giá cho ô kết luận dạng lựa chọn")
        await self._lock_field(workspace_id, field_id)
        reader = AppraisalPageReadService(self.session)
        shown_id, state = await reader.field_override_state(workspace_id, section.section_id, field_id)
        if generation_id != shown_id:
            raise ConflictError("Mục vừa có kết quả mới, vui lòng tải lại trang rồi kiểm tra lại")

        cleaned_comment = (comment.strip() or None) if comment else None
        if value_text is not None:
            cleaned_value = value_text.strip()
            if cleaned_value not in field.options:
                raise BadRequestError("Mức đánh giá không hợp lệ")
            if not cleaned_comment:
                raise BadRequestError("Vui lòng nhập lý do khi đổi đánh giá")
            self.session.add(
                AppraisalBlockEvent(
                    workspace_id=workspace_id,
                    page_id=page.page_id,
                    block_id=str(section.section_id),
                    field_id=field_id,
                    actor_type=AppraisalActorType.USER,
                    user_id=user_id,
                    action=AppraisalAction.EDIT,
                    generation_id=shown_id,
                    content={"value_text": cleaned_value},
                    comment=cleaned_comment,
                )
            )
            await self.session.flush()
            _, state = await reader.field_override_state(workspace_id, section.section_id, field_id)
            return FieldOverrideOut(field_id=field_id, override=state.current)

        if state.current is None:
            raise ConflictError("Ô đánh giá chưa được chuyên viên chỉnh sửa")
        self.session.add(
            AppraisalBlockEvent(
                workspace_id=workspace_id,
                page_id=page.page_id,
                block_id=str(section.section_id),
                field_id=field_id,
                actor_type=AppraisalActorType.USER,
                user_id=user_id,
                action=AppraisalAction.EDIT,
                generation_id=state.scope,
                content={"value_text": None},
                comment=cleaned_comment,
            )
        )
        await self.session.flush()
        return FieldOverrideOut(field_id=field_id, override=None)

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
