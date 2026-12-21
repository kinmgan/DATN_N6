"""Đọc trang thẩm định của một hồ sơ (mục 0.10, 2.7, 3.6, 5 của đặc tả/kế hoạch).

Không ghi gì vào CSDL (ngoại trừ việc tạo phiên bản 1 khi trang chưa có, do `ensure_workspace_pages`).
Trạng thái section, nhãn cảnh báo, field FORMULA và vô hiệu hóa đều tính lúc đọc.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import TerminationReason, TurnStatus, WorkspaceStatus
from app.core.exceptions import NotFoundError
from app.modules.appraisal.catalog import FORMULA_KEYS_BY_KEY
from app.modules.appraisal.defaults import SCREENING_FIELD_CODE
from app.modules.appraisal.dtos.appraisal_page import (
    CellView,
    CommentaryView,
    DisabledInfo,
    FieldView,
    FlowOut,
    FlowScreeningItemOut,
    FlowScreeningOut,
    FlowStepOut,
    FormulaInfo,
    GenerationInfo,
    PageDetail,
    PageSummary,
    SectionStatus,
    SectionView,
    SystemSourceInfo,
)
from app.modules.appraisal.enums import AppraisalAction, AppraisalLayout, AppraisalSourceType
from app.modules.appraisal.models.records import (
    AppraisalBlockEvent,
    AppraisalFieldValue,
    AppraisalGeneration,
    AppraisalPageVersion,
)
from app.modules.appraisal.models.template import AppraisalField, AppraisalPage, AppraisalSection
from app.modules.appraisal.services.display import format_display
from app.modules.appraisal.services.fingerprint import compute_workspace_fingerprint
from app.modules.appraisal.services.flow import (
    CIC_RISK_GROUP_KEY,
    PageInfo,
    SectionInfo,
    build_plan,
    is_screening_section,
)
from app.modules.appraisal.services.formulas import SourceCell, compute_formula
from app.modules.appraisal.services.generation_service import is_turn_stuck
from app.modules.appraisal.services.page_bootstrap import (
    ensure_workspace_pages,
    initial_page_doc,
    list_workspace_sections,
)
from app.modules.conversation.models import InteractionTurn
from app.modules.identity.models import User
from app.modules.investigation.dtos.investigation import EnrichedEvidenceOut
from app.modules.investigation.models import InvestigationRun
from app.modules.investigation.services.investigation_service import _enrich_runs_for_turns_with_session
from app.modules.workspace.models import Workspace

# Thuộc tính định nghĩa field: đổi một trong số này so với ảnh chụp `fields_used` thì section "Template đã đổi"
_TRACKED_FIELD_ATTRS = ("name", "data_type", "options", "hint", "source_type", "source_key", "formula_key")

FAILED_MESSAGE = "Lượt sinh bị lỗi hoặc bị hủy."
STUCK_MESSAGE = "Lượt sinh bị treo quá lâu."


@dataclass(slots=True)
class _Pick:
    status: SectionStatus
    shown: tuple[AppraisalGeneration, InteractionTurn | None] | None = None
    error: str | None = None


@dataclass(slots=True)
class DisabledState:
    """Trạng thái vô hiệu hóa của một field ứng với lần sinh đang hiển thị."""

    current: DisabledInfo | None = None
    previous: DisabledInfo | None = None
    scope: uuid.UUID | None = None  # generation_id của sự kiện đang có hiệu lực


def _disabled_info(event: AppraisalBlockEvent, username: str | None) -> DisabledInfo | None:
    if event.action != AppraisalAction.DISABLE or event.user_id is None:
        return None
    return DisabledInfo(
        by=event.user_id,
        by_name=username,
        at=event.created_at,
        reasons=list(event.reasons or []),
        comment=event.comment,
    )


def resolve_disabled(
    events: Sequence[tuple[AppraisalBlockEvent, str | None]], shown: AppraisalGeneration | None
) -> DisabledState:
    """`events`: DISABLE/ENABLE của một field, mới nhất trước.

    - Có `generation_id`: đánh giá kết quả của lần sinh đó, sinh lại thì hết hiệu lực.
    - Không có `generation_id` (tắt khi chưa sinh): field không hợp với hồ sơ, giữ qua mọi lần sinh.
    """
    shown_id = shown.generation_id if shown is not None else None
    applied = next((e for e in events if e[0].generation_id is None or e[0].generation_id == shown_id), None)
    if applied is not None and (info := _disabled_info(*applied)) is not None:
        return DisabledState(current=info, scope=applied[0].generation_id)
    if shown is None:
        return DisabledState()
    earlier = next(
        (
            e
            for e in events
            if e[0].generation_id not in (None, shown_id) and e[0].created_at < shown.created_at
        ),
        None,
    )
    if earlier is None or (applied is not None and applied[0].created_at > earlier[0].created_at):
        return DisabledState()
    return DisabledState(previous=_disabled_info(*earlier))


@dataclass(slots=True)
class _Ctx:
    workspace_id: uuid.UUID
    active: list[tuple[AppraisalPage, AppraisalSection]]
    sections: dict[uuid.UUID, AppraisalSection]
    fields: dict[uuid.UUID, list[AppraisalField]]  # theo section, gồm cả field đã xóa mềm
    picks: dict[uuid.UUID, _Pick]
    runs: dict[uuid.UUID, InvestigationRun]
    disabled: dict[uuid.UUID, DisabledState]  # theo field_id, ứng với lần sinh đang hiển thị
    values: dict[uuid.UUID, list[AppraisalFieldValue]]  # theo generation đang hiển thị
    fingerprint: str
    enriched: dict[uuid.UUID, list[EnrichedEvidenceOut]] = field(default_factory=dict)  # theo run_id
    lookup: dict[tuple[str, str | None], SourceCell] = field(default_factory=dict)
    names: dict[str, str] = field(default_factory=dict)


def _generation_state(
    gen: AppraisalGeneration,
    turn: InteractionTurn | None,
    failed_comments: dict[uuid.UUID, str | None],
    now: datetime,
) -> tuple[SectionStatus, str | None]:
    if gen.generation_id in failed_comments:
        return "FAILED", failed_comments[gen.generation_id] or FAILED_MESSAGE
    if turn is None:
        return "DONE", None
    if turn.status in (TurnStatus.FAILED, TurnStatus.CANCELED):
        return "FAILED", FAILED_MESSAGE
    if turn.status == TurnStatus.PROCESSING:
        if is_turn_stuck(turn, now=now):
            return "FAILED", STUCK_MESSAGE
        return "GENERATING", None
    return "DONE", None


def _pick_section(
    history: list[tuple[AppraisalGeneration, InteractionTurn | None]],
    failed_comments: dict[uuid.UUID, str | None],
    now: datetime,
) -> _Pick:
    """`history`: mới nhất trước. Lần mới nhất chưa xong/lỗi thì giữ giá trị của lần DONE gần nhất (0.10)."""
    if not history:
        return _Pick("NOT_GENERATED")
    status, error = _generation_state(history[0][0], history[0][1], failed_comments, now)
    if status == "DONE":
        return _Pick("DONE", history[0])
    for gen, turn in history[1:]:
        if _generation_state(gen, turn, failed_comments, now)[0] == "DONE":
            return _Pick(status, (gen, turn), error)
    return _Pick(status, None, error)


def _norm(value: Any) -> Any:
    return list(value) if isinstance(value, (list, tuple)) else value


def _template_changed(snapshot: list[dict[str, Any]], current: list[AppraisalField]) -> bool:
    by_id = {str(item.get("field_id")): item for item in snapshot}
    for f in current:
        old = by_id.get(str(f.field_id))
        if old is None:
            continue  # field mới: tự thêm chỗ trống, không gắn nhãn
        for attr in _TRACKED_FIELD_ATTRS:
            if _norm(old.get(attr)) != _norm(getattr(f, attr)):
                return True
    return False


def _sort_key(cell: CellView) -> tuple[str, int]:
    return (cell.period or "", cell.row_index if cell.row_index is not None else -1)


class AppraisalPageReadService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ── Nạp dữ liệu ──────────────────────────────────────────────────────────

    async def _load(
        self,
        workspace_id: uuid.UUID,
        *,
        extra_section_ids: set[uuid.UUID] | None = None,
        force: dict[uuid.UUID, uuid.UUID] | None = None,
        enrich_for: set[uuid.UUID] | None = None,
    ) -> _Ctx:
        """`force`: section_id -> generation_id muốn xem (lịch sử). `enrich_for`: section cần đầy đủ evidence."""
        s = self.session
        now = datetime.now(UTC)
        active = await list_workspace_sections(s, workspace_id)
        sections: dict[uuid.UUID, AppraisalSection] = {sec.section_id: sec for _, sec in active}
        for extra_id in (extra_section_ids or set()) - set(sections):
            extra = await s.get(AppraisalSection, extra_id)
            if extra is not None:
                sections[extra_id] = extra
        ids = list(sections)

        fields: dict[uuid.UUID, list[AppraisalField]] = defaultdict(list)
        if ids:
            for f in (
                await s.scalars(
                    select(AppraisalField).where(AppraisalField.section_id.in_(ids)).order_by(AppraisalField.position)
                )
            ).all():
                fields[f.section_id].append(f)

        history: dict[uuid.UUID, list[tuple[AppraisalGeneration, InteractionTurn | None]]] = defaultdict(list)
        if ids:
            rows = await s.execute(
                select(AppraisalGeneration, InteractionTurn)
                .outerjoin(InteractionTurn, InteractionTurn.turn_id == AppraisalGeneration.turn_id)
                .where(AppraisalGeneration.workspace_id == workspace_id, AppraisalGeneration.section_id.in_(ids))
                .order_by(AppraisalGeneration.created_at.desc())
            )
            for gen, turn in rows.all():
                history[gen.section_id].append((gen, turn))

        failed_comments = await self._load_failed_comments(workspace_id)

        picks: dict[uuid.UUID, _Pick] = {}
        for sid in ids:
            wanted = (force or {}).get(sid)
            if wanted is not None:
                match = next((h for h in history[sid] if h[0].generation_id == wanted), None)
                if match is None:
                    raise NotFoundError("Lần sinh không tồn tại")
                state, error = _generation_state(match[0], match[1], failed_comments, now)
                picks[sid] = _Pick(state, match, error)
            else:
                picks[sid] = _pick_section(history[sid], failed_comments, now)

        run_ids = [
            p.shown[1].investigation_run_id
            for p in picks.values()
            if p.shown is not None and p.shown[1] is not None and p.shown[1].investigation_run_id is not None
        ]
        runs: dict[uuid.UUID, InvestigationRun] = {}
        if run_ids:
            runs = {
                r.run_id: r
                for r in (await s.scalars(select(InvestigationRun).where(InvestigationRun.run_id.in_(run_ids)))).all()
            }

        shown_ids = [p.shown[0].generation_id for p in picks.values() if p.shown is not None]
        values: dict[uuid.UUID, list[AppraisalFieldValue]] = defaultdict(list)
        if shown_ids:
            for v in (
                await s.scalars(select(AppraisalFieldValue).where(AppraisalFieldValue.generation_id.in_(shown_ids)))
            ).all():
                values[v.generation_id].append(v)

        ctx = _Ctx(
            workspace_id=workspace_id,
            active=active,
            sections=sections,
            fields=fields,
            picks=picks,
            runs=runs,
            disabled=await self._load_disabled(
                workspace_id,
                {
                    f.field_id: picks[sid].shown[0] if picks[sid].shown is not None else None  # type: ignore[index]
                    for sid in ids
                    for f in fields[sid]
                },
            ),
            values=values,
            fingerprint=await compute_workspace_fingerprint(s, workspace_id),
        )
        if enrich_for:
            want = {
                picks[sid].shown[1].investigation_run_id  # type: ignore[union-attr]
                for sid in enrich_for
                if sid in picks
                and picks[sid].shown is not None
                and picks[sid].shown[1] is not None  # type: ignore[index]
                and picks[sid].shown[1].investigation_run_id is not None  # type: ignore[index, union-attr]
            }
            if want:
                loaded = await _enrich_runs_for_turns_with_session(s, workspace_id=workspace_id, run_ids=list(want))
                ctx.enriched = {rid: evs for rid, (_, evs) in loaded.items()}
        self._build_lookup(ctx)
        return ctx

    async def _load_disabled(
        self, workspace_id: uuid.UUID, shown_by_field: dict[uuid.UUID, AppraisalGeneration | None]
    ) -> dict[uuid.UUID, DisabledState]:
        rows = (
            await self.session.execute(
                select(AppraisalBlockEvent, User.username)
                .outerjoin(User, User.user_id == AppraisalBlockEvent.user_id)
                .where(
                    AppraisalBlockEvent.workspace_id == workspace_id,
                    AppraisalBlockEvent.action.in_([AppraisalAction.DISABLE, AppraisalAction.ENABLE]),
                    AppraisalBlockEvent.field_id.in_(shown_by_field),
                )
                .order_by(AppraisalBlockEvent.created_at.desc(), AppraisalBlockEvent.event_id)
            )
        ).all()
        events: dict[uuid.UUID, list[tuple[AppraisalBlockEvent, str | None]]] = defaultdict(list)
        for event, username in rows:
            events[event.field_id].append((event, username))
        return {fid: resolve_disabled(events[fid], shown) for fid, shown in shown_by_field.items()}

    async def field_disabled_state(
        self, workspace_id: uuid.UUID, section_id: uuid.UUID, field_id: uuid.UUID
    ) -> tuple[uuid.UUID | None, DisabledState]:
        """(lần sinh đang hiển thị của section, trạng thái vô hiệu hóa của field ứng với lần sinh đó)."""
        history = (
            await self.session.execute(
                select(AppraisalGeneration, InteractionTurn)
                .outerjoin(InteractionTurn, InteractionTurn.turn_id == AppraisalGeneration.turn_id)
                .where(AppraisalGeneration.workspace_id == workspace_id, AppraisalGeneration.section_id == section_id)
                .order_by(AppraisalGeneration.created_at.desc())
            )
        ).all()
        failed = await self._load_failed_comments(workspace_id)
        pick = _pick_section([(gen, turn) for gen, turn in history], failed, datetime.now(UTC))
        shown = pick.shown[0] if pick.shown is not None else None
        state = (await self._load_disabled(workspace_id, {field_id: shown}))[field_id]
        return (shown.generation_id if shown is not None else None), state

    async def _load_failed_comments(self, workspace_id: uuid.UUID) -> dict[uuid.UUID, str | None]:
        events = await self.session.scalars(
            select(AppraisalBlockEvent).where(
                AppraisalBlockEvent.workspace_id == workspace_id,
                AppraisalBlockEvent.action == AppraisalAction.GENERATION_FAILED,
            )
        )
        return {e.generation_id: e.comment for e in events.all() if e.generation_id is not None}

    def _build_lookup(self, ctx: _Ctx) -> None:
        """Số của mọi field EXTRACT/SYSTEM còn hiệu lực trong hồ sơ, tra theo (mã, kỳ). Section đứng trước thắng."""
        for _, section in ctx.active:
            pick = ctx.picks[section.section_id]
            shown_values = ctx.values.get(pick.shown[0].generation_id, []) if pick.shown else []
            for f in ctx.fields.get(section.section_id, []):
                if f.deleted_at is not None or f.source_type in (
                    AppraisalSourceType.FORMULA,
                    AppraisalSourceType.COMMENTARY,
                ):
                    continue
                ctx.names.setdefault(f.code, f.name)
                disabled = ctx.disabled[f.field_id].current is not None
                for v in shown_values:
                    if v.field_id != f.field_id or v.row_index is not None:
                        continue
                    period = v.period if section.layout == AppraisalLayout.PERIOD else None
                    ctx.lookup.setdefault((f.code, period), SourceCell(v.value_number, disabled))

    # ── Dựng view ────────────────────────────────────────────────────────────

    def _view(self, ctx: _Ctx, section: AppraisalSection) -> SectionView:
        pick = ctx.picks[section.section_id]
        gen, turn = pick.shown if pick.shown else (None, None)
        all_fields = ctx.fields.get(section.section_id, [])
        snapshot: list[dict[str, Any]] = list(gen.fields_used) if gen else []
        snapshot_ids = {str(item.get("field_id")) for item in snapshot}
        current = [f for f in all_fields if f.deleted_at is None]
        shown_fields = [f for f in all_fields if f.deleted_at is None or str(f.field_id) in snapshot_ids]
        if section.deleted_at is not None:
            shown_fields = [f for f in all_fields if str(f.field_id) in snapshot_ids]

        values_by_field: dict[uuid.UUID, list[AppraisalFieldValue]] = defaultdict(list)
        if gen is not None:
            for v in ctx.values.get(gen.generation_id, []):
                values_by_field[v.field_id].append(v)

        evidence_by_id: dict[uuid.UUID, EnrichedEvidenceOut] = {}
        run_id = turn.investigation_run_id if turn is not None else None
        run_evidences = ctx.enriched.get(run_id, []) if run_id is not None else []
        for ev in run_evidences:
            evidence_by_id[ev.evidence_id] = ev

        layout = section.layout
        field_views: list[FieldView] = []
        formula_fields: list[tuple[AppraisalField, FieldView]] = []
        periods: set[str] = set()
        row_count = 0
        commentary_field: AppraisalField | None = None

        for f in shown_fields:
            view = FieldView(
                field_id=f.field_id,
                code=f.code,
                name=f.name,
                source_type=f.source_type,
                data_type=f.data_type,
                deleted=f.deleted_at is not None,
                disabled=ctx.disabled[f.field_id].current,
                previously_disabled=ctx.disabled[f.field_id].previous,
            )
            if f.source_type == AppraisalSourceType.COMMENTARY:
                commentary_field = f
                field_views.append(view)
                continue
            if f.source_type == AppraisalSourceType.FORMULA:
                formula_fields.append((f, view))
                field_views.append(view)
                continue
            for v in values_by_field.get(f.field_id, []):
                cell = CellView(
                    period=v.period if layout == AppraisalLayout.PERIOD else None,
                    row_index=v.row_index,
                    display=format_display(f.data_type, v.value_text, v.value_number),
                    value_text=v.value_text,
                    value_number=v.value_number,
                    flags=list(v.flags or []),
                    evidence=evidence_by_id.get(v.evidence_id) if v.evidence_id is not None else None,
                )
                if f.source_type == AppraisalSourceType.SYSTEM and f.source_key:
                    cell.system_source = SystemSourceInfo(
                        source_key=f.source_key, group=f.source_key.split(".")[0].upper(), at=gen.created_at
                    )
                view.cells.append(cell)
                if cell.period:
                    periods.add(cell.period)
                if cell.row_index is not None:
                    row_count = max(row_count, cell.row_index + 1)
            view.cells.sort(key=_sort_key)
            field_views.append(view)

        for f, view in formula_fields:
            spec = FORMULA_KEYS_BY_KEY.get(f.formula_key or "")
            if spec is None or layout == AppraisalLayout.LIST:
                continue
            if layout == AppraisalLayout.SINGLE:
                targets: list[str | None] = [None]
            else:
                targets = sorted(periods) or sorted(
                    {k[1] for k in ctx.lookup if k[0] == spec.source_field_codes[0] and k[1]}
                )
                periods.update(t for t in targets if t)
            for period in targets:
                result = compute_formula(
                    f.formula_key or "", period, lambda code, at: ctx.lookup.get((code, at)), ctx.names
                )
                view.cells.append(
                    CellView(
                        period=period,
                        display=format_display(f.data_type, None, result.value),
                        value_number=result.value,
                        formula=FormulaInfo(
                            formula_key=spec.key,
                            expression=spec.expression,
                            reason=result.reason,
                        ),
                    )
                )
            view.cells.sort(key=_sort_key)

        labels: list[str] = []
        if gen is not None and section.deleted_at is None:
            run = ctx.runs.get(run_id) if run_id is not None else None
            if run is not None and run.termination_reason == TerminationReason.INSUFFICIENT_EVIDENCE:
                labels.append("INSUFFICIENT_EVIDENCE")
            if "CIC_ID_MISMATCH" in (gen.system_flags or []):
                labels.append("CIC_ID_MISMATCH")
            if run is not None and run.termination_reason == TerminationReason.EXTERNAL_SOURCE_ERROR:
                labels.append("EXTERNAL_UNAVAILABLE")
            if gen.source_fingerprint is not None and gen.source_fingerprint != ctx.fingerprint:
                labels.append("STALE")
            if _template_changed(snapshot, current):
                labels.append("TEMPLATE_CHANGED")
        if section.deleted_at is not None:
            labels.append("REMOVED_FROM_TEMPLATE")

        commentary: CommentaryView | None = None
        if commentary_field is not None:
            cited = {v.evidence_id for vs in values_by_field.values() for v in vs if v.evidence_id is not None}
            commentary = CommentaryView(
                field_id=commentary_field.field_id,
                answer=turn.final_answer if turn is not None else None,
                evidences=[ev for ev in run_evidences if ev.evidence_id not in cited],
                disabled=ctx.disabled[commentary_field.field_id].current,
                previously_disabled=ctx.disabled[commentary_field.field_id].previous,
            )

        return SectionView(
            section_id=section.section_id,
            title=section.title,
            layout=layout,
            deleted=section.deleted_at is not None,
            status=pick.status,
            labels=labels,  # type: ignore[arg-type]
            generation=(
                GenerationInfo(
                    generation_id=gen.generation_id,
                    created_at=gen.created_at,
                    requested_by=gen.requested_by,
                    hint=gen.hint,
                    turn_id=gen.turn_id,
                )
                if gen is not None
                else None
            ),
            periods=sorted(periods),
            row_count=row_count,
            fields=field_views,
            commentary=commentary,
            section_evidences=run_evidences,
            error=pick.error if pick.status == "FAILED" else None,
        )

    # ── API ──────────────────────────────────────────────────────────────────

    async def list_pages(self, workspace_id: uuid.UUID) -> list[PageSummary]:
        await self._ensure(workspace_id)
        ctx = await self._load(workspace_id)
        by_page: dict[uuid.UUID, list[AppraisalSection]] = defaultdict(list)
        pages: dict[uuid.UUID, AppraisalPage] = {}
        for page, section in ctx.active:
            pages[page.page_id] = page
            by_page[page.page_id].append(section)
        out: list[PageSummary] = []
        for page_id, page in pages.items():
            counts: dict[str, int] = defaultdict(int)
            has_labels = False
            for section in by_page[page_id]:
                view = self._view(ctx, section)
                counts[view.status] += 1
                has_labels = has_labels or bool(view.labels)
            out.append(
                PageSummary(
                    page_id=page_id,
                    title=page.title,
                    position=page.position,
                    sections_total=len(by_page[page_id]),
                    sections_by_status=dict(counts),
                    has_labels=has_labels,
                )
            )
        return out

    async def get_page(self, workspace: Workspace, page_id: uuid.UUID) -> PageDetail:
        workspace_id = workspace.workspace_id
        await self._ensure(workspace_id)
        active = await list_workspace_sections(self.session, workspace_id)
        page = next((p for p, _ in active if p.page_id == page_id), None)
        if page is None:
            raise NotFoundError("Trang không tồn tại")
        page_sections = [sec for p, sec in active if p.page_id == page_id]

        version = await self.session.scalar(
            select(AppraisalPageVersion)
            .where(AppraisalPageVersion.workspace_id == workspace_id, AppraisalPageVersion.page_id == page_id)
            .order_by(AppraisalPageVersion.version_no.desc())
            .limit(1)
        )
        version_no = version.version_no if version is not None else 0
        doc: dict[str, Any] = version.doc if version is not None else initial_page_doc(page_sections)
        doc = {**doc, "content": list(doc.get("content") or [])}

        in_doc = {
            node["attrs"]["sectionId"]
            for node in doc["content"]
            if node.get("type") == "appraisalSection" and (node.get("attrs") or {}).get("sectionId")
        }
        # Section mới của template chưa có trong tài liệu: hiện ở cuối trang (lưu lần sau mới ghi vào CSDL)
        for sec in page_sections:
            if str(sec.section_id) not in in_doc:
                doc["content"].append(initial_page_doc([sec])["content"][0])
                in_doc.add(str(sec.section_id))
        doc_ids = {uuid.UUID(x) for x in in_doc}

        ctx = await self._load(workspace_id, extra_section_ids=doc_ids, enrich_for=doc_ids)
        views = {
            str(sid): self._view(ctx, ctx.sections[sid])
            for sid in doc_ids
            if sid in ctx.sections and ctx.sections[sid].page_id == page_id
        }
        return PageDetail(
            page_id=page_id,
            title=page.title,
            version_no=version_no,
            doc=doc,
            sections=views,
            read_only=workspace.status != WorkspaceStatus.READY,
        )

    async def flow_inputs(self, workspace_id: uuid.UUID) -> tuple[list[PageInfo], list[SectionInfo]]:
        """Trang (theo thứ tự) và section còn hiệu lực kèm trạng thái, dùng cho luồng thẩm định (`flow.py`)."""
        ctx = await self._load(workspace_id)
        pages: dict[uuid.UUID, PageInfo] = {}
        sections: list[SectionInfo] = []
        for page, section in ctx.active:
            pages.setdefault(page.page_id, PageInfo(page.page_id, page.title))
            live = [f for f in ctx.fields.get(section.section_id, []) if f.deleted_at is None]
            pick = ctx.picks[section.section_id]
            info = SectionInfo(
                section_id=section.section_id,
                page_id=page.page_id,
                title=section.title,
                status=pick.status,
                is_screening=is_screening_section(live),
            )
            if info.is_screening and pick.shown is not None:
                shown = ctx.values.get(pick.shown[0].generation_id, [])
                for f in live:
                    if ctx.disabled[f.field_id].current is not None:
                        continue  # chuyên viên đã vô hiệu hóa ô này: không tính vào kết luận
                    value = next((v.value_text for v in shown if v.field_id == f.field_id), None)
                    if f.code == SCREENING_FIELD_CODE:
                        info.screening_choice = value
                    elif f.source_type == AppraisalSourceType.SYSTEM and f.source_key == CIC_RISK_GROUP_KEY:
                        info.cic_risk_group = value
            sections.append(info)
        return list(pages.values()), sections

    async def get_flow(self, workspace_id: uuid.UUID) -> FlowOut:
        await self._ensure(workspace_id)
        pages, sections = await self.flow_inputs(workspace_id)
        plan = build_plan(pages, sections)
        return FlowOut(
            screening=FlowScreeningOut(
                result=plan.screening_result,
                items=[
                    FlowScreeningItemOut(
                        section_id=i.section_id, page_id=i.page_id, title=i.title, status=i.status, result=i.result
                    )
                    for i in plan.screening_items
                ],
                finished=plan.phase1_finished,
                blocked=plan.blocked,
                can_continue=plan.can_continue,
            ),
            steps=[
                FlowStepOut(step=v.step, label=v.label, status=v.status, page_ids=v.page_ids) for v in plan.steps
            ],
        )

    async def page_section_views(self, workspace_id: uuid.UUID, page_id: uuid.UUID) -> dict[uuid.UUID, SectionView]:
        """View (không kèm evidence) của các section còn hiệu lực của một trang; dùng cho "Làm mới"."""
        ctx = await self._load(workspace_id)
        return {sec.section_id: self._view(ctx, sec) for page, sec in ctx.active if page.page_id == page_id}

    async def get_generation_view(self, workspace_id: uuid.UUID, generation_id: uuid.UUID) -> SectionView:
        gen = await self.session.get(AppraisalGeneration, generation_id)
        if gen is None or gen.workspace_id != workspace_id:
            raise NotFoundError("Lần sinh không tồn tại")
        ctx = await self._load(
            workspace_id,
            extra_section_ids={gen.section_id},
            force={gen.section_id: generation_id},
            enrich_for={gen.section_id},
        )
        return self._view(ctx, ctx.sections[gen.section_id])

    async def _ensure(self, workspace_id: uuid.UUID) -> None:
        ws = await self.session.get(Workspace, workspace_id)
        if ws is not None and ws.status == WorkspaceStatus.READY:
            await ensure_workspace_pages(self.session, workspace_id)

