"""Luồng thẩm định: cổng sàng lọc, chia pha sinh và trạng thái 6 bước của hồ sơ.

Không lưu gì thêm vào CSDL: pha và kết luận đều suy ra mỗi lần từ template cùng trạng thái các lần sinh.

- Section sàng lọc (bước 2): có field `SCREENING_FIELD_CODE` (AI điền) hoặc field SYSTEM `cic.risk_group`
  (code tính kết luận từ nhóm nợ, không hỏi AI).
- Pha 1 = section sàng lọc + section của trang thuộc bước 1 (tiếp nhận, kiểm tra hồ sơ); pha 3 = section của trang
  cuối template (trang tổng hợp); pha 2 = phần còn lại.
- Pha 2 chỉ tự chạy khi pha 1 xong và cổng khác "Không đạt"; ngược lại chờ chuyên viên bấm "Vẫn tiếp tục".
"""

from __future__ import annotations

import logging
import re
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Literal

from app.infrastructure.database import session_scope
from app.infrastructure.redis import enqueue_job_payload
from app.modules.appraisal.defaults import (
    SCREENING_FAIL,
    SCREENING_FIELD_CODE,
    SCREENING_NEEDS_SUPPLEMENT,
    SCREENING_PASS,
)
from app.modules.appraisal.enums import AppraisalSourceType
from app.workers.schemas import GenerateAppraisalPayload

logger = logging.getLogger(__name__)

CIC_RISK_GROUP_KEY = "cic.risk_group"
AUTO_JOB_KEY = "auto"

ScreeningResult = Literal["PASS", "NEEDS_SUPPLEMENT", "FAIL", "UNKNOWN"]
StepStatus = Literal["WAITING", "BLOCKED", "GENERATING", "PARTIAL", "FAILED", "DONE", "READY"]

# Mức nặng: kết luận cả cổng = mức nặng nhất trong các section sàng lọc
_SEVERITY: dict[ScreeningResult, int] = {"PASS": 0, "UNKNOWN": 1, "NEEDS_SUPPLEMENT": 2, "FAIL": 3}
_FINISHED = ("DONE", "FAILED")

# 6 bước của quy trình thẩm định (mục 1.2.3 tài liệu chương 1)
STEP_LABELS: dict[int, str] = {
    1: "Tiếp nhận hồ sơ",
    2: "Pháp lý và quan hệ tín dụng",
    3: "Hoạt động và tài chính",
    4: "Phương án vay",
    5: "Tài sản bảo đảm và rủi ro",
    6: "Tờ trình",
}
# Trang của template mặc định -> bước. Trang lạ (Admin tự thêm) theo bước của trang đứng trước nó.
PAGE_STEP_BY_TITLE: dict[str, int] = {
    "Kiểm tra tiếp nhận hồ sơ": 1,
    "Pháp lý": 2,
    "Quan hệ tín dụng": 2,
    "Kinh doanh": 3,
    "Tài chính": 3,
    "Phương án vay": 4,
    "Tài sản bảo đảm": 5,
    "Điều kiện và rủi ro": 5,
}


@dataclass(slots=True)
class SectionInfo:
    """Những gì luồng cần biết về một section (dựng từ ngữ cảnh của trang thẩm định)."""

    section_id: uuid.UUID
    page_id: uuid.UUID
    title: str
    status: str  # NOT_GENERATED | GENERATING | FAILED | DONE
    is_screening: bool = False
    # Giá trị lần sinh đang hiển thị (None = chưa có / bị vô hiệu hóa)
    screening_choice: str | None = None
    cic_risk_group: str | None = None


@dataclass(slots=True)
class PageInfo:
    page_id: uuid.UUID
    title: str


@dataclass(slots=True)
class ScreeningItem:
    section_id: uuid.UUID
    page_id: uuid.UUID
    title: str
    status: str
    result: ScreeningResult


@dataclass(slots=True)
class FlowPlan:
    phases: dict[uuid.UUID, int]
    screening_items: list[ScreeningItem]
    screening_result: ScreeningResult
    phase1_finished: bool
    phase2_started: bool
    can_continue: bool  # pha 1 xong mà pha 2 chưa bắt đầu
    blocked: bool  # can_continue và cổng "Không đạt"
    steps: list[StepView] = field(default_factory=list)


@dataclass(slots=True)
class StepView:
    step: int
    label: str
    status: StepStatus
    page_ids: list[uuid.UUID]


# ── Kết luận sàng lọc ─────────────────────────────────────────────────────────


def is_screening_section(fields: Iterable[object]) -> bool:
    """`fields`: các AppraisalField còn hiệu lực của section."""
    for f in fields:
        if getattr(f, "deleted_at", None) is not None:
            continue
        if f.code == SCREENING_FIELD_CODE:  # type: ignore[attr-defined]
            return True
        if f.source_type == AppraisalSourceType.SYSTEM and f.source_key == CIC_RISK_GROUP_KEY:  # type: ignore[attr-defined]
            return True
    return False


def screening_from_choice(value: str | None) -> ScreeningResult:
    if not value:
        return "UNKNOWN"
    norm = value.strip().casefold()
    return {
        SCREENING_PASS.casefold(): "PASS",
        SCREENING_NEEDS_SUPPLEMENT.casefold(): "NEEDS_SUPPLEMENT",
        SCREENING_FAIL.casefold(): "FAIL",
    }.get(norm, "UNKNOWN")


def screening_from_cic(risk_group: str | None) -> ScreeningResult:
    """Nhóm 1 đạt; nhóm 2 (nợ cần chú ý) cần bổ sung giải trình; nhóm 3-5 (nợ xấu) không đạt."""
    if not risk_group:
        return "UNKNOWN"
    match = re.search(r"[1-5]", risk_group)
    if match is None:
        return "UNKNOWN"
    group = int(match.group())
    if group == 1:
        return "PASS"
    if group == 2:
        return "NEEDS_SUPPLEMENT"
    return "FAIL"


def section_screening_result(info: SectionInfo) -> ScreeningResult:
    if info.status != "DONE":
        return "UNKNOWN"
    # Field AI ưu tiên; section chỉ có nhóm nợ CIC thì code tự kết luận
    choice = screening_from_choice(info.screening_choice)
    if choice != "UNKNOWN":
        return choice
    return screening_from_cic(info.cic_risk_group)


def combine_results(results: Iterable[ScreeningResult]) -> ScreeningResult:
    items = list(results)
    if not items:
        return "PASS"  # template không có section sàng lọc: không có cổng
    return max(items, key=lambda r: _SEVERITY[r])


# ── Pha ───────────────────────────────────────────────────────────────────────


def assign_phases(pages: Sequence[PageInfo], sections: Sequence[SectionInfo]) -> dict[uuid.UUID, int]:
    last_page_id = pages[-1].page_id if len(pages) > 1 else None
    steps = page_steps(pages)
    phases: dict[uuid.UUID, int] = {}
    for s in sections:
        if s.is_screening or steps.get(s.page_id) == 1:
            phases[s.section_id] = 1
        elif s.page_id == last_page_id:
            phases[s.section_id] = 3
        else:
            phases[s.section_id] = 2
    return phases


def _finished(items: Iterable[SectionInfo]) -> bool:
    return all(s.status in _FINISHED for s in items)


def _not_generated(items: Iterable[SectionInfo]) -> list[uuid.UUID]:
    return [s.section_id for s in items if s.status == "NOT_GENERATED"]


def plan_next(
    sections: Sequence[SectionInfo],
    phases: dict[uuid.UUID, int],
    screening_result: ScreeningResult,
    *,
    force_continue: bool = False,
) -> list[uuid.UUID]:
    """Section cần xếp hàng sinh tiếp theo. Gọi lại nhiều lần an toàn (job id cố định chống trùng)."""
    by_phase: dict[int, list[SectionInfo]] = {1: [], 2: [], 3: []}
    for s in sections:
        by_phase[phases[s.section_id]].append(s)
    p1, p2, p3 = by_phase[1], by_phase[2], by_phase[3]

    pending1 = _not_generated(p1)
    if pending1:
        return [] if force_continue else pending1
    if not _finished(p1):
        return []
    phase2_started = any(s.status != "NOT_GENERATED" for s in p2)
    if screening_result == "FAIL" and p2 and not phase2_started and not force_continue:
        return []
    pending2 = _not_generated(p2)
    if pending2:
        return pending2
    if not _finished(p2):
        return []
    return _not_generated(p3)


# ── Bước ──────────────────────────────────────────────────────────────────────


def page_steps(pages: Sequence[PageInfo]) -> dict[uuid.UUID, int]:
    out: dict[uuid.UUID, int] = {}
    current = 2
    for p in pages:
        current = PAGE_STEP_BY_TITLE.get(p.title.strip(), current)
        out[p.page_id] = current
    return out


def _step_status(items: Sequence[SectionInfo], *, blocked: bool) -> StepStatus:
    if not items:
        return "WAITING"
    statuses = {s.status for s in items}
    if "GENERATING" in statuses:
        return "GENERATING"
    if statuses == {"NOT_GENERATED"}:
        return "BLOCKED" if blocked else "WAITING"
    if statuses == {"DONE"}:
        return "DONE"
    if "FAILED" in statuses:
        return "FAILED"
    return "PARTIAL"


def build_plan(pages: Sequence[PageInfo], sections: Sequence[SectionInfo]) -> FlowPlan:
    phases = assign_phases(pages, sections)
    items = [
        ScreeningItem(s.section_id, s.page_id, s.title, s.status, section_screening_result(s))
        for s in sections
        if s.is_screening
    ]
    result = combine_results(i.result for i in items)
    p1 = [s for s in sections if phases[s.section_id] == 1]
    p2 = [s for s in sections if phases[s.section_id] == 2]
    phase1_finished = _finished(p1)
    phase2_started = any(s.status != "NOT_GENERATED" for s in p2)
    can_continue = phase1_finished and bool(p2) and not phase2_started
    blocked = can_continue and result == "FAIL"

    steps_of_page = page_steps(pages)
    steps: list[StepView] = []
    for step in (1, 2, 3, 4, 5):
        page_ids = [p.page_id for p in pages if steps_of_page[p.page_id] == step]
        step_sections = [s for s in sections if s.page_id in page_ids]
        if step == 1 and not page_ids:
            status: StepStatus = "DONE"  # không có trang tiếp nhận: hồ sơ đã READY là xong bước 1
        else:
            status = _step_status(step_sections, blocked=blocked and step > 2)
        steps.append(StepView(step, STEP_LABELS[step], status, page_ids))
    all_done = all(v.status == "DONE" for v in steps if v.page_ids)
    steps.append(StepView(6, STEP_LABELS[6], "READY" if all_done else "WAITING", []))

    return FlowPlan(
        phases=phases,
        screening_items=items,
        screening_result=result,
        phase1_finished=phase1_finished,
        phase2_started=phase2_started,
        can_continue=can_continue,
        blocked=blocked,
        steps=steps,
    )


# ── Xếp hàng sinh ─────────────────────────────────────────────────────────────


async def enqueue_sections(
    workspace_id: uuid.UUID,
    section_ids: Sequence[uuid.UUID],
    *,
    user_id: uuid.UUID,
    requested_by: uuid.UUID | None = None,
) -> None:
    for section_id in section_ids:
        await enqueue_job_payload(
            GenerateAppraisalPayload(
                workspace_id=workspace_id,
                section_id=section_id,
                user_id=user_id,
                requested_by=requested_by,
                job_key=AUTO_JOB_KEY,
            )
        )


async def advance_phases(workspace_id: uuid.UUID) -> list[uuid.UUID]:
    """Gọi sau mỗi lần sinh section: xếp hàng pha kế tiếp nếu đủ điều kiện. Không ném lỗi (chỉ log)."""
    # Import muộn: page_read_service -> generation_service -> (worker) -> flow
    from app.modules.appraisal.services.page_bootstrap import pick_actor_user_id
    from app.modules.appraisal.services.page_read_service import AppraisalPageReadService

    try:
        async with session_scope() as session:
            pages, sections = await AppraisalPageReadService(session).flow_inputs(workspace_id)
            if not sections:
                return []
            plan = build_plan(pages, sections)
            next_ids = plan_next(sections, plan.phases, plan.screening_result)
            if not next_ids:
                return []
            user_id = await pick_actor_user_id(session, workspace_id)
        if user_id is None:
            return []
        await enqueue_sections(workspace_id, next_ids, user_id=user_id)
        logger.info(
            "appraisal_phase_advanced",
            extra={"workspace_id": str(workspace_id), "sections": len(next_ids)},
        )
        return next_ids
    except Exception as e:  # noqa: BLE001 - lỗi chuyển pha không được làm hỏng job sinh section
        logger.warning("appraisal_phase_advance_failed", extra={"workspace_id": str(workspace_id), "error": str(e)})
        return []
