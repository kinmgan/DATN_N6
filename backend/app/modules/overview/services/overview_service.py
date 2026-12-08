"""Overview phía chuyên viên: đọc, yêu cầu sinh, thread ẩn, sinh nền và hook READY.

Mỗi section được sinh bằng đúng một `InteractionTurn` (D2) trong một thread ẩn của workspace (D3);
kết quả mới nhất của mỗi (workspace, section) là dòng mới nhất ở `workspace_overview_sections` (D8).
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import AssignmentStatus, DocumentProcessingStatus, TurnStatus, WorkspaceStatus
from app.core.exceptions import BadRequestError
from app.infrastructure.database import session_scope
from app.infrastructure.redis import enqueue_job_payload
from app.modules.conversation.models import ConversationThread, InteractionTurn
from app.modules.conversation.services.conversation_service import ConversationService
from app.modules.knowledge.models import DocumentContent
from app.modules.overview.dtos.overview_user import (
    GenerateOverviewOut,
    OverviewOut,
    OverviewResultOut,
    OverviewSectionOut,
)
from app.modules.overview.models import OverviewTemplateSection, WorkspaceOverviewSection
from app.modules.overview.repositories.overview_repositories import (
    OverviewTemplateRepository,
    OverviewTemplateSectionRepository,
    WorkspaceOverviewSectionRepository,
)
from app.modules.workspace.models import SourceDocument, Workspace, WorkspaceAssignment
from app.workers.schemas import GenerateOverviewPayload

logger = logging.getLogger(__name__)

OVERVIEW_THREAD_TITLE = "Tổng quan hồ sơ"
OVERVIEW_ORIGIN = "overview"
MANUAL_JOB_BUCKET_SECONDS = 30  # chặn bấm đúp "Cập nhật"; ARQ giữ result nên không dùng job_id cố định vĩnh viễn


def is_turn_stuck(turn: InteractionTurn, *, now: datetime | None = None) -> bool:
    """Turn PROCESSING quá `overview_turn_stale_minutes` coi là treo."""
    if turn.status != TurnStatus.PROCESSING:
        return False
    limit = timedelta(minutes=get_settings().overview_turn_stale_minutes)
    return (now or datetime.now(UTC)) - turn.created_at > limit


def _is_busy(turn: InteractionTurn) -> bool:
    return turn.status == TurnStatus.PROCESSING and not is_turn_stuck(turn)


async def compute_workspace_fingerprint(session: AsyncSession, workspace_id: uuid.UUID) -> str:
    """SHA-256 trên (doc_id, content_id, status, processing_version) của tài liệu ĐÃ xử lý xong (INDEXED), theo doc_id.

    `processing_version` tăng mỗi lần xử lý lại (OCR lại) nên khối đã sinh từ văn bản cũ bị coi là stale.
    Lần xử lý đầu (version <= 1) không thêm hậu tố để fingerprint đã lưu trước migration 0007 không đổi.

    Cố ý KHÔNG tính thời điểm external query: chính lượt sinh overview cũng gọi truy vấn ngoài (agent) nên
    sẽ làm khối bị coi là stale ngay sau khi sinh. Tài liệu chưa xong/lỗi không được tính.
    """
    rows = (
        await session.execute(
            select(
                SourceDocument.doc_id,
                SourceDocument.content_id,
                DocumentContent.status,
                DocumentContent.processing_version,
            )
            .join(DocumentContent, DocumentContent.content_id == SourceDocument.content_id)
            .where(
                SourceDocument.workspace_id == workspace_id,
                DocumentContent.status == DocumentProcessingStatus.INDEXED,
            )
            .order_by(SourceDocument.doc_id)
        )
    ).all()
    payload = ";".join(
        f"{doc_id}|{content_id}|{getattr(status, 'value', status)}" + (f"|v{version}" if version > 1 else "")
        for doc_id, content_id, status, version in rows
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def _manual_job_key(section_ids: list[uuid.UUID]) -> str:
    digest = hashlib.sha1(",".join(sorted(str(s) for s in section_ids)).encode()).hexdigest()[:12]
    return f"manual:{digest}:{int(time.time() // MANUAL_JOB_BUCKET_SECONDS)}"


class OverviewService:
    def __init__(self, session: AsyncSession, *, conversation_service: ConversationService | None = None):
        self.session = session
        self.templates = OverviewTemplateRepository(session)
        self.sections = OverviewTemplateSectionRepository(session)
        self.results = WorkspaceOverviewSectionRepository(session)
        self._conversation_service = conversation_service

    @property
    def conversation_service(self) -> ConversationService:
        if self._conversation_service is None:
            self._conversation_service = ConversationService(self.session)
        return self._conversation_service

    # ---- đọc ------------------------------------------------------------
    async def get_overview(self, workspace_id: uuid.UUID) -> OverviewOut:
        tpl = await self.templates.get_active()
        if tpl is None:
            return OverviewOut()
        sections = await self.sections.list_active(tpl.template_id)
        latest = await self.results.latest_by_section(workspace_id, [s.section_id for s in sections])

        run_ids = [t.investigation_run_id for _, t in latest.values() if t.investigation_run_id is not None]
        enriched: dict[uuid.UUID, tuple[Any, list[Any]]] = {}
        if run_ids:
            enriched = await self.conversation_service.investigation_service.enrich_runs_for_turns(
                workspace_id, run_ids, session=self.session
            )

        # Chỉ tính fingerprint hiện tại (1 query) khi có ít nhất một kết quả mang fingerprint.
        current_fp: str | None = None
        if any(row.source_fingerprint is not None for row, _ in latest.values()):
            current_fp = await compute_workspace_fingerprint(self.session, workspace_id)

        now = datetime.now(UTC)
        out_sections: list[OverviewSectionOut] = []
        generating = False
        for sec in sections:
            result: OverviewResultOut | None = None
            row_turn = latest.get(sec.section_id)
            if row_turn is not None:
                row, turn = row_turn
                stuck = is_turn_stuck(turn, now=now)
                generating = generating or _is_busy(turn)
                run, evidences = enriched.get(turn.investigation_run_id, (None, [])) if turn.investigation_run_id else (None, [])
                result = OverviewResultOut(
                    turn_id=turn.turn_id,
                    thread_id=turn.thread_id,
                    status=TurnStatus.FAILED if stuck else turn.status,
                    is_stuck=stuck,
                    answer=turn.final_answer,
                    run_status=run.status if run is not None else None,
                    termination_reason=run.termination_reason if run is not None else None,
                    evidences=list(evidences),
                    generated_at=row.created_at,
                    is_stale=row.source_fingerprint is not None and row.source_fingerprint != current_fp,
                )
            out_sections.append(
                OverviewSectionOut(
                    section_id=sec.section_id,
                    title=sec.title,
                    width=sec.width,  # type: ignore[arg-type]
                    style=sec.style,  # type: ignore[arg-type]
                    icon=sec.icon,
                    position=sec.position,
                    result=result,
                )
            )
        return OverviewOut(
            template_id=tpl.template_id,
            template_name=tpl.name,
            sections=out_sections,
            has_active_template=True,
            needs_generation=bool(sections) and not latest and not generating,
            is_generating=generating,
        )

    # ---- yêu cầu sinh -----------------------------------------------------
    async def generate(
        self, user_id: uuid.UUID, workspace_id: uuid.UUID, section_ids: list[uuid.UUID] | None = None
    ) -> GenerateOverviewOut:
        tpl = await self.templates.get_active()
        if tpl is None:
            raise BadRequestError("Chưa có template Tổng quan nào được kích hoạt")
        active = {s.section_id: s for s in await self.sections.list_active(tpl.template_id)}
        if section_ids:
            unknown = [str(sid) for sid in dict.fromkeys(section_ids) if sid not in active]
            if unknown:
                raise BadRequestError("Section không thuộc template đang kích hoạt", details={"section_ids": unknown})
            wanted = list(dict.fromkeys(section_ids))
        else:
            wanted = list(active)
        latest = await self.results.latest_by_section(workspace_id, wanted)
        skipped = [sid for sid in wanted if sid in latest and _is_busy(latest[sid][1])]
        accepted = [sid for sid in wanted if sid not in skipped]
        if accepted:
            await enqueue_job_payload(
                GenerateOverviewPayload(
                    workspace_id=workspace_id,
                    section_ids=accepted,
                    user_id=user_id,
                    job_key=_manual_job_key(accepted),
                )
            )
        return GenerateOverviewOut(accepted_section_ids=accepted, skipped_section_ids=skipped)


# ---- thread ẩn ------------------------------------------------------------
async def get_or_create_hidden_thread(session: AsyncSession, workspace_id: uuid.UUID) -> uuid.UUID:
    """Tìm hoặc tạo thread ẩn của workspace; khóa advisory theo workspace để không tạo trùng.

    Thread ẩn = thread có ít nhất một turn nằm trong `workspace_overview_sections`. Thread vừa tạo mà chưa có turn
    (khoảng ngắn trước khi `stream_turn` tạo turn đầu) được tái sử dụng bằng tiêu đề + không có turn, nên thread
    mồ côi không tích lũy và hai worker đồng thời không tạo hai thread.
    Khóa được giữ đến hết transaction của `session` (commit/rollback).
    """
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": f"overview:{workspace_id}"}
    )
    found = await session.scalar(
        select(ConversationThread.thread_id)
        .join(InteractionTurn, InteractionTurn.thread_id == ConversationThread.thread_id)
        .join(WorkspaceOverviewSection, WorkspaceOverviewSection.turn_id == InteractionTurn.turn_id)
        .where(ConversationThread.workspace_id == workspace_id)
        .order_by(ConversationThread.created_at)
        .limit(1)
    )
    if found is not None:
        return found
    orphan = await session.scalar(
        select(ConversationThread.thread_id)
        .where(
            ConversationThread.workspace_id == workspace_id,
            ConversationThread.title == OVERVIEW_THREAD_TITLE,
            ~select(InteractionTurn.turn_id).where(InteractionTurn.thread_id == ConversationThread.thread_id).exists(),
        )
        .order_by(ConversationThread.created_at)
        .limit(1)
    )
    if orphan is not None:
        return orphan
    thread = ConversationThread(workspace_id=workspace_id, title=OVERVIEW_THREAD_TITLE)
    session.add(thread)
    await session.flush()
    return thread.thread_id


# ---- sinh ngầm khi READY (D9/D10) --------------------------------------------
async def pick_actor_user_id(session: AsyncSession, workspace_id: uuid.UUID) -> uuid.UUID | None:
    """D10: chuyên viên đang ASSIGNED; không có thì admin đã phân công (bản phân công mới nhất); không có thì None."""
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


async def enqueue_overview_on_ready(workspace_id: uuid.UUID) -> bool:
    """Gọi SAU khi transaction CREATED -> READY đã commit. Không bao giờ ném lỗi (chỉ log).

    Bỏ qua khi: không có template active/section active, workspace đã có kết quả overview, không chọn được user.
    Trả True nếu đã enqueue job.
    """
    try:
        async with session_scope() as session:
            tpl = await OverviewTemplateRepository(session).get_active()
            if tpl is None:
                return False
            sections = await OverviewTemplateSectionRepository(session).list_active(tpl.template_id)
            if not sections:
                return False
            if await WorkspaceOverviewSectionRepository(session).has_results_for_workspace(workspace_id):
                return False
            ws = await session.get(Workspace, workspace_id)
            if ws is None or ws.status != WorkspaceStatus.READY:
                return False
            user_id = await pick_actor_user_id(session, workspace_id)
            if user_id is None:
                logger.info("overview_on_ready_skipped_no_assignee", extra={"workspace_id": str(workspace_id)})
                return False
            section_ids = [s.section_id for s in sections]
        await enqueue_job_payload(
            GenerateOverviewPayload(
                workspace_id=workspace_id, section_ids=section_ids, user_id=user_id, job_key="auto"
            )
        )
        logger.info("overview_on_ready_enqueued", extra={"workspace_id": str(workspace_id)})
        return True
    except Exception as e:  # noqa: BLE001 - lỗi overview không được làm hỏng luồng đồng bộ tài liệu
        logger.warning("overview_on_ready_failed", extra={"workspace_id": str(workspace_id), "error": str(e)})
        return False


# ---- chạy sinh (worker) ----------------------------------------------------
async def _run_section(
    conversation: ConversationService,
    *,
    workspace_id: uuid.UUID,
    thread_id: uuid.UUID,
    user_id: uuid.UUID,
    section: OverviewTemplateSection,
) -> str:
    """Sinh 1 section. Trả 'done' | 'failed' | 'skipped'. Không ném lỗi."""
    try:
        async with session_scope() as session:
            latest = await WorkspaceOverviewSectionRepository(session).latest_by_section(
                workspace_id, [section.section_id]
            )
            if section.section_id in latest and _is_busy(latest[section.section_id][1]):
                return "skipped"

        async def _link(session: AsyncSession, turn_id: uuid.UUID) -> None:
            # Fingerprint tính lúc bắt đầu sinh: tài liệu bổ sung trong lúc sinh sẽ khiến khối bị đánh dấu stale.
            fingerprint = await compute_workspace_fingerprint(session, workspace_id)
            await WorkspaceOverviewSectionRepository(session).create(
                workspace_id=workspace_id,
                section_id=section.section_id,
                turn_id=turn_id,
                source_fingerprint=fingerprint,
            )

        last_type = None
        async for ev in conversation.stream_turn(
            workspace_id,
            thread_id,
            user_id,
            section.prompt,
            force_intent="INVESTIGATE",
            use_history=False,
            trace_metadata={"origin": OVERVIEW_ORIGIN, "section_id": str(section.section_id)},
            on_turn_created=_link,
        ):
            last_type = ev.get("type")  # tiêu thụ hết generator (không break) để stream_turn tự đóng gọn
        return "done" if last_type == "final" else "failed"  # "error" hoặc luồng kết thúc bất thường
    except Exception as e:  # noqa: BLE001
        logger.warning(
            "overview_section_failed",
            extra={"workspace_id": str(workspace_id), "section_id": str(section.section_id), "error": str(e)},
        )
        return "failed"


async def run_generation(
    workspace_id: uuid.UUID,
    section_ids: list[uuid.UUID],
    user_id: uuid.UUID,
    *,
    conversation_service: ConversationService | None = None,
) -> dict[str, int]:
    """Sinh các section (tối đa `overview_max_concurrency` song song). Tiêu thụ hết generator của `stream_turn`."""
    counts = {"done": 0, "failed": 0, "skipped": 0}
    async with session_scope() as session:
        ws = await session.get(Workspace, workspace_id)
        if ws is None or ws.status != WorkspaceStatus.READY:
            logger.info("overview_generation_skipped_workspace", extra={"workspace_id": str(workspace_id)})
            return counts
        stmt = select(OverviewTemplateSection).where(OverviewTemplateSection.is_active.is_(True))
        if section_ids:
            stmt = stmt.where(OverviewTemplateSection.section_id.in_(section_ids))
        else:
            tpl = await OverviewTemplateRepository(session).get_active()
            if tpl is None:
                return counts
            stmt = stmt.where(OverviewTemplateSection.template_id == tpl.template_id)
        sections = list(
            (await session.scalars(stmt.order_by(OverviewTemplateSection.position))).all()
        )
        session.expunge_all()
        if not sections:
            return counts
        thread_id = await get_or_create_hidden_thread(session, workspace_id)

    conversation = conversation_service or ConversationService()
    sem = asyncio.Semaphore(max(1, get_settings().overview_max_concurrency))

    async def _one(sec: OverviewTemplateSection) -> str:
        async with sem:
            return await _run_section(
                conversation, workspace_id=workspace_id, thread_id=thread_id, user_id=user_id, section=sec
            )

    for status in await asyncio.gather(*(_one(s) for s in sections)):
        counts[status] += 1
    logger.info("overview_generation_finished", extra={"workspace_id": str(workspace_id), **counts})
    return counts
