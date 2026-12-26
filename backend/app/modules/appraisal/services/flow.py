"""Luồng thẩm định: 4 giai đoạn có khóa (tiếp nhận -> sàng lọc sơ bộ -> thẩm định chi tiết -> tổng hợp rủi ro).

Không lưu gì thêm vào CSDL: giai đoạn, kết luận và khóa đều suy ra mỗi lần từ template cùng trạng thái các lần sinh.

- Trang -> giai đoạn: theo tên trang của template mặc định (`STAGE_BY_PAGE_TITLE`); trang lạ vào "Thẩm định chi tiết".
- Kết luận của giai đoạn:
  - còn section chưa sinh xong (chưa sinh, đang sinh, lỗi) -> PENDING (xám);
  - section có ô kết luận: ô `SCREENING_FIELD_CODE` (AI điền) hoặc ô SYSTEM `cic.risk_group` (code tính từ nhóm nợ)
    -> kết luận nặng nhất trong các ô còn hiệu lực: PASS (xanh), NEEDS_SUPPLEMENT (vàng), FAIL (đỏ);
  - không có ô kết luận nào -> PASS khi mọi section đã sinh xong.
- Khóa: giai đoạn 1 luôn mở; giai đoạn k mở khi giai đoạn k-1 mở và PASS. AI chỉ sinh section của giai đoạn đã mở.
- Chuyên viên thấy AI kết luận sai: vô hiệu hóa ô kết luận (có lý do, ghi dấu vết) -> ô đó không được tính;
  hoặc bổ sung tài liệu rồi sinh lại.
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
    DETAIL_SUMMARY_SECTION_TITLES,
    OVERALL_ASSESSMENT_SECTION_TITLE,
    PILLAR_VERDICT_CLARIFY,
    PILLAR_VERDICT_FIELD_CODE,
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

Verdict = Literal["PASS", "NEEDS_SUPPLEMENT", "FAIL"]
StageStatus = Literal["PENDING", "PASS", "NEEDS_SUPPLEMENT", "FAIL"]
VerdictKind = Literal["CHOICE", "CIC"]

_SEVERITY: dict[Verdict, int] = {"PASS": 0, "NEEDS_SUPPLEMENT": 1, "FAIL": 2}

STAGE_INTAKE, STAGE_SCREENING, STAGE_DETAIL, STAGE_SUMMARY = 1, 2, 3, 4
STAGE_LABELS: dict[int, str] = {
    STAGE_INTAKE: "Tiếp nhận hồ sơ",
    STAGE_SCREENING: "Sàng lọc sơ bộ",
    STAGE_DETAIL: "Thẩm định chi tiết",
    STAGE_SUMMARY: "Đánh giá & Kết luận",
}
# Tạm ánh xạ cứng theo tên trang của template mặc định (chưa có cột giai đoạn trên trang)
STAGE_BY_PAGE_TITLE: dict[str, int] = {
    "Kiểm tra tiếp nhận hồ sơ": STAGE_INTAKE,
    "Pháp lý": STAGE_SCREENING,
    "Quan hệ tín dụng": STAGE_SCREENING,
    "Kinh doanh": STAGE_DETAIL,
    "Tài chính": STAGE_DETAIL,
    "Phương án vay": STAGE_DETAIL,
    "Tài sản bảo đảm": STAGE_DETAIL,
    "Điều kiện và rủi ro": STAGE_SUMMARY,
}


@dataclass(slots=True)
class SectionInfo:
    """Những gì luồng cần biết về một section (dựng từ ngữ cảnh của trang thẩm định)."""

    section_id: uuid.UUID
    page_id: uuid.UUID
    title: str
    status: str  # NOT_GENERATED | GENERATING | FAILED | DONE
    # Section có ô kết luận (kể cả khi chuyên viên đã vô hiệu hóa ô đó)
    has_verdict: bool = False
    # Giá trị lần sinh đang hiển thị của các ô kết luận CÒN hiệu lực (None = ô trống)
    verdict_values: list[tuple[VerdictKind, str | None]] = field(default_factory=list)
    # Chuyên viên đã ghi đè ít nhất một ô kết luận của section
    has_override: bool = False


@dataclass(slots=True)
class PageInfo:
    page_id: uuid.UUID
    title: str


@dataclass(slots=True)
class VerdictItem:
    section_id: uuid.UUID
    page_id: uuid.UUID
    title: str
    status: str
    result: Verdict | None  # None: section chưa sinh xong
    overridden: bool  # chuyên viên đã vô hiệu hóa mọi ô kết luận của section


@dataclass(slots=True)
class StageView:
    stage: int
    label: str
    status: StageStatus
    locked: bool
    page_ids: list[uuid.UUID]
    total: int
    done: int
    generating: int
    failed: int
    items: list[VerdictItem]


@dataclass(slots=True)
class FlowPlan:
    stages: list[StageView]
    stage_of_section: dict[uuid.UUID, int]

    def unlocked(self, stage: int) -> bool:
        return not self.stages[stage - 1].locked


# ── Ô kết luận ────────────────────────────────────────────────────────────────


def is_verdict_field(f: object) -> bool:
    if f.code in (SCREENING_FIELD_CODE, PILLAR_VERDICT_FIELD_CODE):  # type: ignore[attr-defined]
        return True
    return f.source_type == AppraisalSourceType.SYSTEM and f.source_key == CIC_RISK_GROUP_KEY  # type: ignore[attr-defined]


def verdict_kind(f: object) -> VerdictKind:
    return "CHOICE" if f.code in (SCREENING_FIELD_CODE, PILLAR_VERDICT_FIELD_CODE) else "CIC"  # type: ignore[attr-defined]


def verdict_from_choice(value: str | None) -> Verdict:
    """Ô trống hoặc giá trị lạ: AI chưa đủ căn cứ để kết luận -> cần bổ sung."""
    norm = (value or "").strip().casefold()
    if norm == SCREENING_PASS.casefold():
        return "PASS"
    if norm == SCREENING_FAIL.casefold():
        return "FAIL"
    if norm in (SCREENING_NEEDS_SUPPLEMENT.casefold(), PILLAR_VERDICT_CLARIFY.casefold()):
        return "NEEDS_SUPPLEMENT"
    return "NEEDS_SUPPLEMENT"


def verdict_from_cic(risk_group: str | None) -> Verdict:
    """Nhóm 1-2 đạt (nhóm 2 là rủi ro, nêu ở tổng hợp); nhóm 3-5 (nợ xấu) không đạt; không có dữ liệu cần bổ sung."""
    match = re.search(r"[1-5]", risk_group or "")
    if match is None:
        return "NEEDS_SUPPLEMENT"
    return "PASS" if int(match.group()) <= 2 else "FAIL"


def worst(results: Iterable[Verdict]) -> Verdict:
    return max(results, key=lambda r: _SEVERITY[r], default="PASS")


def section_verdict(info: SectionInfo) -> Verdict | None:
    """None khi section chưa sinh xong. Section không còn ô kết luận nào hiệu lực tính là đạt."""
    if info.status != "DONE":
        return None
    return worst(
        verdict_from_choice(value) if kind == "CHOICE" else verdict_from_cic(value)
        for kind, value in info.verdict_values
    )


# ── Giai đoạn ─────────────────────────────────────────────────────────────────


def page_stages(pages: Sequence[PageInfo]) -> dict[uuid.UUID, int]:
    return {p.page_id: STAGE_BY_PAGE_TITLE.get(p.title.strip(), STAGE_DETAIL) for p in pages}


def _stage_status(sections: Sequence[SectionInfo]) -> StageStatus:
    if any(s.status != "DONE" for s in sections):
        return "PENDING"
    return worst(v for s in sections if (v := section_verdict(s)) is not None)


def build_plan(pages: Sequence[PageInfo], sections: Sequence[SectionInfo]) -> FlowPlan:
    stage_of_page = page_stages(pages)
    stage_of_section = {s.section_id: stage_of_page.get(s.page_id, STAGE_DETAIL) for s in sections}
    stages: list[StageView] = []
    unlocked = True
    for stage in (STAGE_INTAKE, STAGE_SCREENING, STAGE_DETAIL, STAGE_SUMMARY):
        items = [s for s in sections if stage_of_section[s.section_id] == stage]
        status = _stage_status(items)
        stages.append(
            StageView(
                stage=stage,
                label=STAGE_LABELS[stage],
                status=status,
                locked=not unlocked,
                page_ids=[p.page_id for p in pages if stage_of_page[p.page_id] == stage],
                total=len(items),
                done=sum(s.status == "DONE" for s in items),
                generating=sum(s.status == "GENERATING" for s in items),
                failed=sum(s.status == "FAILED" for s in items),
                items=[
                    VerdictItem(
                        section_id=s.section_id,
                        page_id=s.page_id,
                        title=s.title,
                        status=s.status,
                        result=section_verdict(s),
                        overridden=(not s.verdict_values) or s.has_override,
                    )
                    for s in items
                    if s.has_verdict
                ],
            )
        )
        # Giai đoạn 3 (Thẩm định chi tiết) không khóa Giai đoạn 4 khi có trụ cột Không đạt / Cần làm rõ;
        # chỉ cần sinh xong toàn bộ các mục của Giai đoạn 3 là mở Giai đoạn 4 để chuyên viên tổng hợp & kết luận.
        unlocked = unlocked and (status != "PENDING" if stage == STAGE_DETAIL else status == "PASS")
    return FlowPlan(stages=stages, stage_of_section=stage_of_section)


def plan_next(plan: FlowPlan, sections: Sequence[SectionInfo]) -> list[uuid.UUID]:
    """Section chưa sinh lần nào thuộc các giai đoạn đã mở. Gọi lại nhiều lần an toàn (job id cố định chống trùng).

    - Trong Giai đoạn 3, mục «Nhận định ...» đầu mỗi trang chỉ xếp hàng khi mọi mục khác của trang đó đã `DONE`.
    - Trong Giai đoạn 4, mục «Đánh giá tổng hợp» chỉ được xếp hàng khi mọi mục khác của GĐ 4 đã sinh xong (`DONE`).
    """
    summary_others_done = all(
        s.status == "DONE"
        for s in sections
        if plan.stage_of_section[s.section_id] == STAGE_SUMMARY
        and s.title.strip() != OVERALL_ASSESSMENT_SECTION_TITLE
    )
    detail_page_others_done: dict[uuid.UUID, bool] = {}
    for s in sections:
        if plan.stage_of_section[s.section_id] == STAGE_DETAIL and s.title.strip() not in DETAIL_SUMMARY_SECTION_TITLES:
            detail_page_others_done[s.page_id] = detail_page_others_done.get(s.page_id, True) and s.status == "DONE"
    out: list[uuid.UUID] = []
    for s in sections:
        if s.status != "NOT_GENERATED":
            continue
        stage = plan.stage_of_section[s.section_id]
        if not plan.unlocked(stage):
            continue
        if (
            stage == STAGE_DETAIL
            and s.title.strip() in DETAIL_SUMMARY_SECTION_TITLES
            and not detail_page_others_done.get(s.page_id, True)
        ):
            continue
        if stage == STAGE_SUMMARY and s.title.strip() == OVERALL_ASSESSMENT_SECTION_TITLE and not summary_others_done:
            continue
        out.append(s.section_id)
    return out


def locked_reason(plan: FlowPlan, section_id: uuid.UUID) -> str | None:
    stage = plan.stage_of_section.get(section_id)
    if stage is None or plan.unlocked(stage):
        return None
    blocker = next(
        v
        for v in plan.stages
        if (v.status == "PENDING" if v.stage == STAGE_DETAIL else v.status != "PASS")
    )
    if blocker.stage == STAGE_DETAIL:
        return f'Giai đoạn "{STAGE_LABELS[stage]}" chỉ mở khi giai đoạn "{blocker.label}" hoàn thành'
    return f'Giai đoạn "{STAGE_LABELS[stage]}" chỉ mở khi giai đoạn "{blocker.label}" đạt'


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


async def advance_stages(workspace_id: uuid.UUID) -> list[uuid.UUID]:
    """Gọi sau mỗi lần sinh section: xếp hàng section của giai đoạn vừa mở khóa. Không ném lỗi (chỉ log)."""
    # Import muộn: page_read_service -> generation_service -> (worker) -> flow
    from app.modules.appraisal.services.page_bootstrap import pick_actor_user_id
    from app.modules.appraisal.services.page_read_service import AppraisalPageReadService

    try:
        async with session_scope() as session:
            pages, sections = await AppraisalPageReadService(session).flow_inputs(workspace_id)
            if not sections:
                return []
            next_ids = plan_next(build_plan(pages, sections), sections)
            if not next_ids:
                return []
            user_id = await pick_actor_user_id(session, workspace_id)
        if user_id is None:
            return []
        await enqueue_sections(workspace_id, next_ids, user_id=user_id)
        logger.info(
            "appraisal_stage_advanced", extra={"workspace_id": str(workspace_id), "sections": len(next_ids)}
        )
        return next_ids
    except Exception as e:  # noqa: BLE001 - lỗi chuyển giai đoạn không được làm hỏng job sinh section
        logger.warning(
            "appraisal_stage_advance_failed", extra={"workspace_id": str(workspace_id), "error": str(e)}
        )
        return []
