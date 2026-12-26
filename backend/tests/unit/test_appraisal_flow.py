"""Luồng thẩm định 4 giai đoạn có khóa: ô kết luận, kết luận giai đoạn, khóa và section sinh tiếp (services/flow.py)."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest

from app.modules.appraisal.defaults import DEFAULT_PAGES, SCREENING_FIELD_CODE
from app.modules.appraisal.enums import AppraisalSourceType
from app.modules.appraisal.services.flow import (
    STAGE_DETAIL,
    STAGE_INTAKE,
    STAGE_SCREENING,
    STAGE_SUMMARY,
    PageInfo,
    SectionInfo,
    build_plan,
    is_verdict_field,
    locked_reason,
    page_stages,
    plan_next,
    section_verdict,
    verdict_from_choice,
    verdict_from_cic,
    worst,
)


def _field(code: str, source_type: str = AppraisalSourceType.EXTRACT, source_key: str | None = None):
    return SimpleNamespace(code=code, source_type=source_type, source_key=source_key)


def test_default_template_verdict_sections_are_in_screening_stage():
    titles = {p.title: p for p in DEFAULT_PAGES}
    stages = page_stages([PageInfo(uuid.uuid4(), t) for t in titles])
    by_title = dict(zip(titles, stages.values(), strict=True))
    verdict = [
        (p.title, s.title, by_title[p.title])
        for p in DEFAULT_PAGES
        for s in p.sections
        if any(is_verdict_field(_field(f.code, f.source_type, f.source_key)) for f in s.fields)
    ]
    assert verdict == [
        ("Pháp lý", "Đăng ký doanh nghiệp", STAGE_SCREENING),
        ("Pháp lý", "Ngành nghề và chính sách", STAGE_SCREENING),
        ("Quan hệ tín dụng", "Tổng hợp CIC", STAGE_SCREENING),
        ("Kinh doanh", "Nhận định kinh doanh", STAGE_DETAIL),
        ("Tài chính", "Nhận định tài chính", STAGE_DETAIL),
        ("Phương án vay", "Nhận định phương án vay", STAGE_DETAIL),
        ("Tài sản bảo đảm", "Nhận định tài sản bảo đảm", STAGE_DETAIL),
    ]


def test_is_verdict_field():
    assert is_verdict_field(_field(SCREENING_FIELD_CODE))
    assert is_verdict_field(_field("nhom_no", AppraisalSourceType.SYSTEM, "cic.risk_group"))
    assert not is_verdict_field(_field("nhom_no", AppraisalSourceType.EXTRACT, "cic.risk_group"))


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Đạt", "PASS"),
        (" cần bổ sung ", "NEEDS_SUPPLEMENT"),
        ("KHÔNG ĐẠT", "FAIL"),
        ("khác", "NEEDS_SUPPLEMENT"),
        (None, "NEEDS_SUPPLEMENT"),
    ],
)
def test_verdict_from_choice(value, expected):
    assert verdict_from_choice(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1", "PASS"),
        ("Nhóm 2", "PASS"),
        ("3", "FAIL"),
        ("5", "FAIL"),
        ("", "NEEDS_SUPPLEMENT"),
        (None, "NEEDS_SUPPLEMENT"),
        ("abc", "NEEDS_SUPPLEMENT"),
    ],
)
def test_verdict_from_cic(value, expected):
    assert verdict_from_cic(value) == expected


def test_worst():
    assert worst(["PASS", "NEEDS_SUPPLEMENT"]) == "NEEDS_SUPPLEMENT"
    assert worst(["NEEDS_SUPPLEMENT", "FAIL"]) == "FAIL"
    assert worst([]) == "PASS"


def test_section_verdict():
    sid, pid = uuid.uuid4(), uuid.uuid4()
    running = SectionInfo(sid, pid, "CIC", "GENERATING", True, [("CIC", "4")])
    assert section_verdict(running) is None
    assert section_verdict(SectionInfo(sid, pid, "CIC", "DONE", True, [("CIC", "4")])) == "FAIL"
    both = SectionInfo(sid, pid, "X", "DONE", True, [("CHOICE", "Đạt"), ("CIC", "4")])
    assert section_verdict(both) == "FAIL"  # nặng nhất
    # Chuyên viên vô hiệu hóa mọi ô kết luận: section tính là đạt
    assert section_verdict(SectionInfo(sid, pid, "CIC", "DONE", True, [])) == "PASS"


# ── Kịch bản trên một hồ sơ thu nhỏ ───────────────────────────────────────────


class _Case:
    """Tiếp nhận (1), Pháp lý (1 có kết luận + 1 thường), Tài chính (1), Điều kiện và rủi ro (1)."""

    def __init__(self) -> None:
        self.pages = [
            PageInfo(uuid.uuid4(), "Kiểm tra tiếp nhận hồ sơ"),
            PageInfo(uuid.uuid4(), "Pháp lý"),
            PageInfo(uuid.uuid4(), "Tài chính"),
            PageInfo(uuid.uuid4(), "Điều kiện và rủi ro"),
        ]
        intake, legal, finance, risk = (p.page_id for p in self.pages)
        self.checklist = SectionInfo(uuid.uuid4(), intake, "Hồ sơ đề nghị vay", "NOT_GENERATED")
        self.gate = SectionInfo(
            uuid.uuid4(), legal, "Đăng ký doanh nghiệp", "NOT_GENERATED", True, [("CHOICE", None)]
        )
        self.related = SectionInfo(uuid.uuid4(), legal, "Công ty liên quan", "NOT_GENERATED")
        self.balance = SectionInfo(uuid.uuid4(), finance, "Cân đối kế toán", "NOT_GENERATED")
        self.risk = SectionInfo(uuid.uuid4(), risk, "Rủi ro", "NOT_GENERATED")
        self.sections = [self.checklist, self.gate, self.related, self.balance, self.risk]

    def plan(self):
        return build_plan(self.pages, self.sections)

    def next(self) -> list[uuid.UUID]:
        return plan_next(self.plan(), self.sections)

    def set_gate(self, value: str | None) -> None:
        self.gate.status, self.gate.verdict_values = "DONE", [("CHOICE", value)]


def test_page_stages_hardcoded_and_unknown_page_is_detail():
    case = _Case()
    case.pages.append(PageInfo(uuid.uuid4(), "Trang riêng"))
    stages = page_stages(case.pages)
    assert [stages[p.page_id] for p in case.pages] == [
        STAGE_INTAKE,
        STAGE_SCREENING,
        STAGE_DETAIL,
        STAGE_SUMMARY,
        STAGE_DETAIL,
    ]


def test_pass_unlocks_stages_in_order():
    case = _Case()
    plan = case.plan()
    assert [(v.status, v.locked) for v in plan.stages] == [
        ("PENDING", False),
        ("PENDING", True),
        ("PENDING", True),
        ("PENDING", True),
    ]
    assert case.next() == [case.checklist.section_id]

    case.checklist.status = "DONE"
    assert case.next() == [case.gate.section_id, case.related.section_id]

    case.related.status = "DONE"
    case.gate.status = "GENERATING"
    assert case.next() == []

    case.set_gate("Đạt")
    assert case.next() == [case.balance.section_id]

    case.balance.status = "DONE"
    assert case.next() == [case.risk.section_id]

    case.risk.status = "DONE"
    plan = case.plan()
    assert [(v.status, v.locked) for v in plan.stages] == [("PASS", False)] * 4
    assert case.next() == []


@pytest.mark.parametrize(
    ("value", "status"),
    [("Cần bổ sung", "NEEDS_SUPPLEMENT"), ("Không đạt", "FAIL"), (None, "NEEDS_SUPPLEMENT")],
)
def test_not_pass_locks_next_stages(value, status):
    case = _Case()
    case.checklist.status = case.related.status = "DONE"
    case.set_gate(value)
    plan = case.plan()
    assert plan.stages[1].status == status
    assert plan.stages[2].locked and plan.stages[3].locked
    assert case.next() == []
    reason = locked_reason(plan, case.balance.section_id)
    assert reason is not None and "Sàng lọc sơ bộ" in reason
    assert locked_reason(plan, case.gate.section_id) is None


def test_overridden_verdict_unlocks():
    case = _Case()
    case.checklist.status = case.related.status = "DONE"
    case.set_gate("Không đạt")
    case.gate.verdict_values = []  # chuyên viên vô hiệu hóa ô kết luận
    plan = case.plan()
    assert plan.stages[1].status == "PASS"
    assert plan.stages[1].items[0].overridden is True
    assert case.next() == [case.balance.section_id]


def test_failed_section_keeps_stage_pending_and_locked():
    case = _Case()
    case.checklist.status = "FAILED"
    plan = case.plan()
    assert plan.stages[0].status == "PENDING" and plan.stages[0].failed == 1
    assert plan.stages[1].locked
    assert case.next() == []


def test_stage_counts_and_items():
    case = _Case()
    case.checklist.status = "DONE"
    case.gate.status = "GENERATING"
    plan = case.plan()
    screening = plan.stages[1]
    assert (screening.total, screening.done, screening.generating, screening.failed) == (2, 0, 1, 0)
    assert [(i.section_id, i.result) for i in screening.items] == [(case.gate.section_id, None)]
    assert plan.stages[1].page_ids == [case.pages[1].page_id]


def test_template_without_intake_page_starts_with_screening():
    case = _Case()
    case.pages.pop(0)
    case.sections.remove(case.checklist)
    plan = case.plan()
    assert (plan.stages[0].status, plan.stages[0].total) == ("PASS", 0)
    assert case.next() == [case.gate.section_id, case.related.section_id]


def test_detail_stage_verdict_does_not_lock_summary_stage():
    case = _Case()
    case.checklist.status = "DONE"
    case.set_gate("Đạt")
    case.related.status = "DONE"
    case.balance.status = "DONE"
    case.balance.has_verdict = True
    case.balance.verdict_values = [("CHOICE", "Không đạt")]

    plan = case.plan()
    assert plan.stages[STAGE_DETAIL - 1].status == "FAIL"
    assert not plan.stages[STAGE_SUMMARY - 1].locked


def test_human_override_value_updates_verdict_and_flag():
    case = _Case()
    case.checklist.status = case.related.status = "DONE"
    case.set_gate("Đạt")
    case.balance.status = "DONE"
    case.balance.has_verdict = True
    case.balance.has_override = True
    case.balance.verdict_values = [("CHOICE", "Đạt")]

    plan = case.plan()
    detail = plan.stages[STAGE_DETAIL - 1]
    assert detail.status == "PASS"
    assert detail.items[0].result == "PASS"
    assert detail.items[0].overridden is True


def test_resolve_override_lifecycle():
    from datetime import UTC, datetime, timedelta
    from types import SimpleNamespace

    from app.modules.appraisal.enums import AppraisalAction
    from app.modules.appraisal.services.page_read_service import resolve_override

    t0 = datetime(2026, 12, 26, 10, 0, tzinfo=UTC)
    uid = uuid.uuid4()
    gen1 = SimpleNamespace(generation_id=uuid.uuid4(), created_at=t0)
    gen2 = SimpleNamespace(generation_id=uuid.uuid4(), created_at=t0 + timedelta(minutes=5))

    ev_set = SimpleNamespace(
        action=AppraisalAction.EDIT,
        user_id=uid,
        generation_id=gen1.generation_id,
        content={"value_text": "Đạt"},
        comment="Đã xác minh thực tế",
        created_at=t0 + timedelta(minutes=1),
    )
    ev_revert = SimpleNamespace(
        action=AppraisalAction.EDIT,
        user_id=uid,
        generation_id=gen1.generation_id,
        content={"value_text": None},
        comment=None,
        created_at=t0 + timedelta(minutes=2),
    )

    state = resolve_override([(ev_set, "ngan")], gen1)
    assert state.current is not None and state.current.value_text == "Đạt"
    assert state.current.comment == "Đã xác minh thực tế"

    reverted = resolve_override([(ev_revert, "ngan"), (ev_set, "ngan")], gen1)
    assert reverted.current is None

    after_regen = resolve_override([(ev_set, "ngan")], gen2)
    assert after_regen.current is None
    assert after_regen.previous is not None and after_regen.previous.value_text == "Đạt"
