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
from app.modules.appraisal.defaults import (
    CLARIFICATION_SECTION_TITLE,
    CROSS_CHECK_SECTION_TITLE,
    DETAIL_SUMMARY_SECTION_TITLES,
    LEGACY_RISK_SECTION_TITLE,
    OVERALL_ASSESSMENT_SECTION_TITLE,
)
from app.modules.appraisal.dtos.appraisal_page import (
    CellView,
    CommentaryView,
    DisabledInfo,
    FieldOverrideInfo,
    FieldView,
    FlowBriefOut,
    FlowOut,
    FlowStageOut,
    FlowVerdictItemOut,
    FormulaInfo,
    GenerationInfo,
    PageDetail,
    PageSummary,
    SectionStatus,
    SectionView,
    SystemSourceInfo,
)
from app.modules.appraisal.enums import (
    AppraisalAction,
    AppraisalDataType,
    AppraisalLayout,
    AppraisalSourceType,
)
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
    STAGE_BY_PAGE_TITLE,
    STAGE_DETAIL,
    STAGE_SUMMARY,
    PageInfo,
    SectionInfo,
    build_plan,
    is_verdict_field,
    verdict_kind,
)
from app.modules.appraisal.services.formulas import (
    FLAG_CROSS_CHECK_MISMATCH,
    FLAG_CROSS_CHECK_WARNING,
    SourceCell,
    compute_formula,
)
from app.modules.appraisal.services.generation_service import is_turn_stuck
from app.modules.appraisal.services.page_bootstrap import (
    ensure_workspace_pages,
    initial_page_doc,
    list_workspace_sections,
)
from app.modules.appraisal.services.value_normalizer import FLAG_CITATION_DROPPED, NUMERIC_TYPES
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
DEFAULT_DIGEST_MAX_CHARS = 12_000


def _extract_node_text(node: dict[str, Any]) -> str:
    if node.get("type") == "appraisalSection":
        return ""
    if node.get("type") == "text":
        return str(node.get("text") or "")
    parts = [_extract_node_text(child) for child in (node.get("content") or []) if isinstance(child, dict)]
    joiner = "" if node.get("type") in ("paragraph", "heading") else "\n"
    return joiner.join(p for p in parts if p)


_DECISION_LABELS: dict[str, str] = {
    "APPROVE": "Đề xuất cho vay",
    "CONDITIONAL": "Cho vay có điều kiện",
    "REJECT": "Từ chối",
}


def _extract_analyst_notes(doc: dict[str, Any] | None) -> list[str]:
    if not doc:
        return []
    notes: list[str] = []
    for node in doc.get("content") or []:
        if not isinstance(node, dict) or node.get("type") == "appraisalSection":
            continue
        if node.get("type") == "analystConclusion":
            attrs = node.get("attrs") or {}
            parts = []
            dec = _DECISION_LABELS.get(str(attrs.get("decision") or ""))
            if dec:
                parts.append(f"Đề xuất: {dec}")
            if attrs.get("amount"):
                parts.append(f"Số tiền: {attrs['amount']}")
            if attrs.get("term"):
                parts.append(f"Thời hạn: {attrs['term']}")
            if attrs.get("conditions"):
                parts.append(f"Điều kiện: {attrs['conditions']}")
            if attrs.get("rationale"):
                parts.append(f"Lý do: {attrs['rationale']}")
            if parts:
                notes.append("Kết luận của chuyên viên — " + "; ".join(parts))
            continue
        text = _extract_node_text(node).strip()
        if text:
            notes.append(text)
    return notes


def _extract_doc_conclusion(doc: dict[str, Any] | None) -> tuple[bool, str | None]:
    if not doc:
        return False, None
    for node in doc.get("content") or []:
        if not isinstance(node, dict):
            continue
        if node.get("type") == "analystConclusion":
            attrs = node.get("attrs") or {}
            dec = attrs.get("decision")
            return True, dec if isinstance(dec, str) and dec in _DECISION_LABELS else None
    for node in doc.get("content") or []:
        if not isinstance(node, dict) or node.get("type") != "heading":
            continue
        text = _extract_node_text(node).strip().casefold()
        if text.startswith("kết luận"):
            return True, None
    return False, None


def _doc_has_conclusion(doc: dict[str, Any] | None) -> bool:
    return _extract_doc_conclusion(doc)[0]


def _format_cell_for_digest(cell: CellView) -> str | None:
    if cell.display:
        return cell.display
    if cell.formula and cell.formula.reason:
        return f"Không tính được ({cell.formula.reason})"
    return None


def _render_section_digest(view: SectionView, *, include_commentary: bool) -> list[str]:
    lines: list[str] = []
    data_fields = [f for f in view.fields if f.source_type != AppraisalSourceType.COMMENTARY and not f.disabled]
    if view.layout == AppraisalLayout.LIST:
        for row_idx in range(view.row_count):
            row_parts: list[str] = []
            for f in data_fields:
                cell = next((c for c in f.cells if c.row_index == row_idx), None)
                if cell is None:
                    continue
                val = _format_cell_for_digest(cell)
                if val:
                    row_parts.append(f"{f.name}: {val}")
            if row_parts:
                lines.append(f"- Dòng {row_idx + 1}: " + "; ".join(row_parts))
    elif view.layout == AppraisalLayout.PERIOD:
        for f in data_fields:
            period_parts: list[str] = []
            for cell in f.cells:
                val = _format_cell_for_digest(cell)
                if val:
                    label = cell.period or ""
                    period_parts.append(f"{label}: {val}" if label else val)
            if period_parts:
                lines.append(f"- {f.name}: " + " | ".join(period_parts))
    else:
        for f in data_fields:
            if f.override is not None:
                note = f" — {f.override.comment}" if f.override.comment else ""
                lines.append(f"- {f.name}: {f.override.value_text} (Chuyên viên xác nhận{note})")
                continue
            for cell in f.cells:
                val = _format_cell_for_digest(cell)
                if val:
                    lines.append(f"- {f.name}: {val}")
                    break

    if include_commentary and view.commentary and not view.commentary.disabled and view.commentary.answer:
        answer = " ".join(view.commentary.answer.split())
        if answer:
            lines.append(f"- Nhận xét AI: {answer}")
    return lines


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


@dataclass(slots=True)
class OverrideState:
    """Trạng thái ghi đè đánh giá của chuyên viên trên một field ứng với lần sinh đang hiển thị."""

    current: FieldOverrideInfo | None = None
    previous: FieldOverrideInfo | None = None
    scope: uuid.UUID | None = None


def _override_info(event: AppraisalBlockEvent, username: str | None) -> FieldOverrideInfo | None:
    if event.action != AppraisalAction.EDIT or event.user_id is None:
        return None
    val = (event.content or {}).get("value_text") if isinstance(event.content, dict) else None
    if not isinstance(val, str) or not val.strip():
        return None
    return FieldOverrideInfo(
        value_text=val.strip(),
        by=event.user_id,
        by_name=username,
        at=event.created_at,
        comment=event.comment,
    )


def resolve_override(
    events: Sequence[tuple[AppraisalBlockEvent, str | None]], shown: AppraisalGeneration | None
) -> OverrideState:
    """`events`: EDIT của một field, mới nhất trước.

    - Có `generation_id`: ghi đè cho lần sinh đó, sinh lại thì hết hiệu lực (chuyển thành `previous` để nhắc).
    - `content = {"value_text": null}`: hoàn tác về đánh giá AI.
    """
    shown_id = shown.generation_id if shown is not None else None
    applied = next((e for e in events if e[0].generation_id is None or e[0].generation_id == shown_id), None)
    if applied is not None and (info := _override_info(*applied)) is not None:
        return OverrideState(current=info, scope=applied[0].generation_id)
    if shown is None:
        return OverrideState()
    earlier = next(
        (
            e
            for e in events
            if e[0].generation_id not in (None, shown_id) and e[0].created_at < shown.created_at
        ),
        None,
    )
    if earlier is None or (applied is not None and applied[0].created_at > earlier[0].created_at):
        return OverrideState()
    return OverrideState(previous=_override_info(*earlier))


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
    overrides: dict[uuid.UUID, OverrideState] = field(default_factory=dict)  # theo field_id, ứng với lần sinh đang hiển thị
    enriched: dict[uuid.UUID, list[EnrichedEvidenceOut]] = field(default_factory=dict)  # theo run_id
    lookup: dict[tuple[str, str | None], SourceCell] = field(default_factory=dict)
    text_lookup: dict[str, str] = field(default_factory=dict)
    periods_by_code: dict[str, list[str]] = field(default_factory=dict)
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

        shown_by_field = {
            f.field_id: picks[sid].shown[0] if picks[sid].shown is not None else None  # type: ignore[index]
            for sid in ids
            for f in fields[sid]
        }
        ctx = _Ctx(
            workspace_id=workspace_id,
            active=active,
            sections=sections,
            fields=fields,
            picks=picks,
            runs=runs,
            disabled=await self._load_disabled(workspace_id, shown_by_field),
            overrides=await self._load_overrides(workspace_id, shown_by_field),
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

    async def _load_overrides(
        self, workspace_id: uuid.UUID, shown_by_field: dict[uuid.UUID, AppraisalGeneration | None]
    ) -> dict[uuid.UUID, OverrideState]:
        if not shown_by_field:
            return {}
        rows = (
            await self.session.execute(
                select(AppraisalBlockEvent, User.username)
                .outerjoin(User, User.user_id == AppraisalBlockEvent.user_id)
                .where(
                    AppraisalBlockEvent.workspace_id == workspace_id,
                    AppraisalBlockEvent.action == AppraisalAction.EDIT,
                    AppraisalBlockEvent.field_id.in_(shown_by_field),
                )
                .order_by(AppraisalBlockEvent.created_at.desc(), AppraisalBlockEvent.event_id)
            )
        ).all()
        events: dict[uuid.UUID, list[tuple[AppraisalBlockEvent, str | None]]] = defaultdict(list)
        for event, username in rows:
            events[event.field_id].append((event, username))
        return {fid: resolve_override(events[fid], shown) for fid, shown in shown_by_field.items()}

    async def field_override_state(
        self, workspace_id: uuid.UUID, section_id: uuid.UUID, field_id: uuid.UUID
    ) -> tuple[uuid.UUID | None, OverrideState]:
        """(lần sinh đang hiển thị của section, trạng thái ghi đè đánh giá của field ứng với lần sinh đó)."""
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
        state = (await self._load_overrides(workspace_id, {field_id: shown}))[field_id]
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
                    if period is not None:
                        bucket = ctx.periods_by_code.setdefault(f.code, [])
                        if period not in bucket:
                            bucket.append(period)
                    elif not disabled and v.value_text:
                        ctx.text_lookup.setdefault(f.code, v.value_text)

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
                options=list(f.options) if f.options else None,
                deleted=f.deleted_at is not None,
                disabled=ctx.disabled[f.field_id].current,
                previously_disabled=ctx.disabled[f.field_id].previous,
                override=ctx.overrides.get(f.field_id, OverrideState()).current,
                previously_overridden=ctx.overrides.get(f.field_id, OverrideState()).previous,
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
                raw_flags = list(v.flags or [])
                if f.data_type not in NUMERIC_TYPES:
                    raw_flags = [fl for fl in raw_flags if fl != FLAG_CITATION_DROPPED]
                cell = CellView(
                    period=v.period if layout == AppraisalLayout.PERIOD else None,
                    row_index=v.row_index,
                    display=format_display(f.data_type, v.value_text, v.value_number),
                    value_text=v.value_text,
                    value_number=v.value_number,
                    flags=raw_flags,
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

        has_cross_check_alert = False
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
                    f.formula_key or "",
                    period,
                    lambda code, at: ctx.lookup.get((code, at)),
                    ctx.names,
                    available_periods=ctx.periods_by_code,
                    text_lookup=ctx.text_lookup.get,
                )
                if (
                    not view.disabled
                    and any(fl in (FLAG_CROSS_CHECK_MISMATCH, FLAG_CROSS_CHECK_WARNING) for fl in result.flags)
                ):
                    has_cross_check_alert = True
                view.cells.append(
                    CellView(
                        period=period,
                        display=result.display_override or format_display(f.data_type, None, result.value),
                        value_number=result.value,
                        flags=list(result.flags),
                        formula=FormulaInfo(
                            formula_key=spec.key,
                            expression=spec.expression,
                            reason=result.reason,
                            detail=result.detail,
                        ),
                    )
                )
            view.cells.sort(key=_sort_key)

        labels: list[str] = []
        if has_cross_check_alert and section.deleted_at is None:
            labels.append("CROSS_CHECK_ALERT")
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

    async def _latest_page_docs(
        self, workspace_id: uuid.UUID, page_ids: Sequence[uuid.UUID]
    ) -> dict[uuid.UUID, dict[str, Any]]:
        if not page_ids:
            return {}
        rows = (
            await self.session.scalars(
                select(AppraisalPageVersion)
                .where(
                    AppraisalPageVersion.workspace_id == workspace_id,
                    AppraisalPageVersion.page_id.in_(page_ids),
                )
                .order_by(AppraisalPageVersion.page_id, AppraisalPageVersion.version_no.desc())
            )
        ).all()
        docs: dict[uuid.UUID, dict[str, Any]] = {}
        for row in rows:
            docs.setdefault(row.page_id, row.doc)
        return docs

    async def stage_digest(
        self,
        workspace_id: uuid.UUID,
        *,
        include_stage4: bool = False,
        only_page_id: uuid.UUID | None = None,
        exclude_section_id: uuid.UUID | None = None,
        max_chars: int = DEFAULT_DIGEST_MAX_CHARS,
    ) -> str:
        """Tóm tắt số liệu, nhận xét AI và ý kiến chuyên viên của các giai đoạn trước (bơm vào GĐ 4 hoặc nhận định trang).

        Khi vượt trần `max_chars`, cắt nhận xét AI trước và giữ nguyên số liệu + ý kiến chuyên viên.
        """
        ctx = await self._load(workspace_id)
        by_page: dict[uuid.UUID, list[AppraisalSection]] = defaultdict(list)
        pages: dict[uuid.UUID, AppraisalPage] = {}
        for page, section in ctx.active:
            if only_page_id is not None:
                if page.page_id != only_page_id:
                    continue
            else:
                stage = STAGE_BY_PAGE_TITLE.get(page.title.strip(), STAGE_DETAIL)
                if stage > STAGE_SUMMARY or (stage == STAGE_SUMMARY and not include_stage4):
                    continue
            pages[page.page_id] = page
            by_page[page.page_id].append(section)

        if not pages:
            return ""

        docs = await self._latest_page_docs(workspace_id, list(pages))

        def _assemble(*, include_commentary: bool) -> str:
            page_chunks: list[str] = []
            for page_id, page in pages.items():
                section_chunks: list[str] = []
                for section in by_page[page_id]:
                    if section.section_id == exclude_section_id:
                        continue
                    if section.title.strip() == CROSS_CHECK_SECTION_TITLE:
                        continue
                    view = self._view(ctx, section)
                    sec_lines = _render_section_digest(view, include_commentary=include_commentary)
                    if sec_lines:
                        section_chunks.append(f"### {section.title}\n" + "\n".join(sec_lines))
                notes = _extract_analyst_notes(docs.get(page_id))
                if notes:
                    section_chunks.append("### Ý kiến chuyên viên\n" + "\n".join(f"- {n}" for n in notes))
                if section_chunks:
                    page_chunks.append(f"## Trang: {page.title}\n" + "\n".join(section_chunks))
            return "\n\n".join(page_chunks)

        full = _assemble(include_commentary=True)
        if len(full) <= max_chars:
            return full
        trimmed = _assemble(include_commentary=False)
        if len(trimmed) <= max_chars:
            return trimmed
        suffix = "\n... (đã rút gọn)"
        return trimmed[: max(0, max_chars - len(suffix))].rstrip() + suffix

    async def _build_brief(self, workspace_id: uuid.UUID, ctx: _Ctx) -> FlowBriefOut:
        company_name = ctx.text_lookup.get("ten_doanh_nghiep")
        loan_purpose = ctx.text_lookup.get("muc_dich_vay")

        req_cell = ctx.lookup.get(("so_tien_de_nghi", None))
        requested_amount: str | None = None
        if req_cell is not None and not req_cell.disabled and req_cell.number is not None:
            requested_amount = format_display(AppraisalDataType.MONEY, None, req_cell.number)

        term_cell = ctx.lookup.get(("thoi_han_vay", None))
        loan_term_months: str | None = None
        if term_cell is not None and not term_cell.disabled and term_cell.number is not None:
            term_display = format_display(AppraisalDataType.NUMBER, None, term_cell.number)
            if term_display:
                loan_term_months = f"{term_display} tháng"

        clarification_count = 0
        clarification_section_id: uuid.UUID | None = None
        clarification_page_id: uuid.UUID | None = None
        assessment_section_id: uuid.UUID | None = None
        assessment_page_id: uuid.UUID | None = None
        summary_page_ids: list[uuid.UUID] = []

        for page, section in ctx.active:
            if STAGE_BY_PAGE_TITLE.get(page.title.strip(), STAGE_DETAIL) == STAGE_SUMMARY:
                if page.page_id not in summary_page_ids:
                    summary_page_ids.append(page.page_id)
            title = section.title.strip()
            if title in (CLARIFICATION_SECTION_TITLE, LEGACY_RISK_SECTION_TITLE) and clarification_section_id is None:
                clarification_section_id = section.section_id
                clarification_page_id = page.page_id
                view = self._view(ctx, section)
                if view.status == "DONE":
                    clarification_count = view.row_count
            elif title == OVERALL_ASSESSMENT_SECTION_TITLE and assessment_section_id is None:
                assessment_section_id = section.section_id
                assessment_page_id = page.page_id

        summary_docs = await self._latest_page_docs(workspace_id, summary_page_ids)
        has_conclusion = False
        conclusion_decision: str | None = None
        for doc in summary_docs.values():
            found, decision = _extract_doc_conclusion(doc)
            if found:
                has_conclusion = True
                if decision:
                    conclusion_decision = decision
                    break

        return FlowBriefOut(
            company_name=company_name,
            requested_amount=requested_amount,
            loan_term_months=loan_term_months,
            loan_purpose=loan_purpose,
            clarification_count=clarification_count,
            clarification_section_id=clarification_section_id,
            clarification_page_id=clarification_page_id,
            assessment_section_id=assessment_section_id,
            assessment_page_id=assessment_page_id,
            has_conclusion=has_conclusion,
            conclusion_decision=conclusion_decision,
        )

    async def cross_check_alerts(self, workspace_id: uuid.UUID) -> list[str]:
        """Danh sách mô tả các sai lệch đối chiếu chéo đang có cờ cảnh báo (dùng để bơm vào prompt AI GĐ 4)."""
        ctx = await self._load(workspace_id)
        alerts: list[str] = []
        for _, section in ctx.active:
            for f in ctx.fields.get(section.section_id, []):
                if f.deleted_at is not None or f.source_type != AppraisalSourceType.FORMULA:
                    continue
                if ctx.disabled[f.field_id].current is not None:
                    continue
                spec = FORMULA_KEYS_BY_KEY.get(f.formula_key or "")
                if spec is None or not spec.is_cross_check:
                    continue
                result = compute_formula(
                    spec.key,
                    None,
                    lambda code, at: ctx.lookup.get((code, at)),
                    ctx.names,
                    available_periods=ctx.periods_by_code,
                    text_lookup=ctx.text_lookup.get,
                )
                if FLAG_CROSS_CHECK_MISMATCH in result.flags:
                    tag = "LỆCH TRỌNG YẾU"
                elif FLAG_CROSS_CHECK_WARNING in result.flags:
                    tag = "CẦN LƯU Ý"
                else:
                    continue
                detail = result.detail or result.display_override or ""
                alerts.append(f"- [{tag}] {f.name}: {detail}".strip())
        return alerts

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
        # Section mới của template chưa có trong tài liệu: mục nhận định/đánh giá tổng hợp chèn lên đầu, còn lại ở cuối
        inserted_head = 0
        for sec in page_sections:
            if str(sec.section_id) not in in_doc:
                node = initial_page_doc([sec])["content"][0]
                if sec.title.strip() in DETAIL_SUMMARY_SECTION_TITLES or sec.title.strip() == OVERALL_ASSESSMENT_SECTION_TITLE:
                    doc["content"].insert(inserted_head, node)
                    inserted_head += 1
                else:
                    doc["content"].append(node)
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

    def _flow_inputs_from_ctx(self, ctx: _Ctx) -> tuple[list[PageInfo], list[SectionInfo]]:
        pages: dict[uuid.UUID, PageInfo] = {}
        sections: list[SectionInfo] = []
        for page, section in ctx.active:
            pages.setdefault(page.page_id, PageInfo(page.page_id, page.title))
            verdict_fields = [
                f for f in ctx.fields.get(section.section_id, []) if f.deleted_at is None and is_verdict_field(f)
            ]
            pick = ctx.picks[section.section_id]
            info = SectionInfo(
                section_id=section.section_id,
                page_id=page.page_id,
                title=section.title,
                status=pick.status,
                has_verdict=bool(verdict_fields),
            )
            shown = ctx.values.get(pick.shown[0].generation_id, []) if pick.shown is not None else []
            for f in verdict_fields:
                if ctx.disabled[f.field_id].current is not None:
                    continue  # chuyên viên đã vô hiệu hóa ô này: không tính vào kết luận
                ov = ctx.overrides.get(f.field_id, OverrideState()).current
                if ov is not None:
                    info.has_override = True
                    info.verdict_values.append((verdict_kind(f), ov.value_text))
                    continue
                value = next((v.value_text for v in shown if v.field_id == f.field_id), None)
                info.verdict_values.append((verdict_kind(f), value))
            sections.append(info)
        return list(pages.values()), sections

    async def flow_inputs(self, workspace_id: uuid.UUID) -> tuple[list[PageInfo], list[SectionInfo]]:
        """Trang (theo thứ tự) và section còn hiệu lực kèm trạng thái, dùng cho luồng thẩm định (`flow.py`)."""
        ctx = await self._load(workspace_id)
        return self._flow_inputs_from_ctx(ctx)

    async def get_flow(self, workspace_id: uuid.UUID) -> FlowOut:
        await self._ensure(workspace_id)
        ctx = await self._load(workspace_id)
        pages, sections = self._flow_inputs_from_ctx(ctx)
        plan = build_plan(pages, sections)
        brief = await self._build_brief(workspace_id, ctx)
        return FlowOut(
            stages=[
                FlowStageOut(
                    stage=v.stage,
                    label=v.label,
                    status=v.status,
                    locked=v.locked,
                    page_ids=v.page_ids,
                    total=v.total,
                    done=v.done,
                    generating=v.generating,
                    failed=v.failed,
                    items=[
                        FlowVerdictItemOut(
                            section_id=i.section_id,
                            page_id=i.page_id,
                            title=i.title,
                            status=i.status,
                            result=i.result,
                            overridden=i.overridden,
                        )
                        for i in v.items
                    ],
                )
                for v in plan.stages
            ],
            brief=brief,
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

