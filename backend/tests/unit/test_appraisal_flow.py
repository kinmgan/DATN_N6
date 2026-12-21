"""Luồng thẩm định: kết luận sàng lọc, chia pha, chọn section sinh tiếp và trạng thái 6 bước (services/flow.py)."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest

from app.modules.appraisal.defaults import DEFAULT_PAGES, SCREENING_FIELD_CODE
from app.modules.appraisal.enums import AppraisalSourceType
from app.modules.appraisal.services.flow import (
    PageInfo,
    SectionInfo,
    build_plan,
    combine_results,
    is_screening_section,
    page_steps,
    plan_next,
    screening_from_choice,
    screening_from_cic,
    section_screening_result,
)


def _field(code: str, source_type: str = AppraisalSourceType.EXTRACT, source_key: str | None = None, deleted=None):
    return SimpleNamespace(code=code, source_type=source_type, source_key=source_key, deleted_at=deleted)


def test_default_template_has_three_screening_sections():
    screening = [
        (p.title, s.title)
        for p in DEFAULT_PAGES
        for s in p.sections
        if is_screening_section(_field(f.code, f.source_type, f.source_key) for f in s.fields)
    ]
    assert screening == [
        ("Pháp lý", "Đăng ký doanh nghiệp"),
        ("Pháp lý", "Ngành nghề và chính sách"),
        ("Quan hệ tín dụng", "Tổng hợp CIC"),
    ]


def test_is_screening_ignores_deleted_field():
    assert not is_screening_section([_field(SCREENING_FIELD_CODE, deleted="x")])
    assert is_screening_section([_field("nhom_no", AppraisalSourceType.SYSTEM, "cic.risk_group")])
    assert not is_screening_section([_field("nhom_no", AppraisalSourceType.EXTRACT, "cic.risk_group")])


@pytest.mark.parametrize(
    ("value", "expected"),
    [("Đạt", "PASS"), (" cần bổ sung ", "NEEDS_SUPPLEMENT"), ("KHÔNG ĐẠT", "FAIL"), ("khác", "UNKNOWN"), (None, "UNKNOWN")],
)
def test_screening_from_choice(value, expected):
    assert screening_from_choice(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [("1", "PASS"), ("Nhóm 2", "NEEDS_SUPPLEMENT"), ("3", "FAIL"), ("5", "FAIL"), ("", "UNKNOWN"), ("abc", "UNKNOWN")],
)
def test_screening_from_cic(value, expected):
    assert screening_from_cic(value) == expected


def test_section_result_only_counts_finished_sections():
    sid, pid = uuid.uuid4(), uuid.uuid4()
    running = SectionInfo(sid, pid, "CIC", "GENERATING", True, cic_risk_group="4")
    assert section_screening_result(running) == "UNKNOWN"
    done = SectionInfo(sid, pid, "CIC", "DONE", True, cic_risk_group="4")
    assert section_screening_result(done) == "FAIL"
    # Field AI có giá trị thì ưu tiên hơn nhóm nợ
    both = SectionInfo(sid, pid, "X", "DONE", True, screening_choice="Đạt", cic_risk_group="4")
    assert section_screening_result(both) == "PASS"


def test_combine_takes_most_severe():
    assert combine_results(["PASS", "NEEDS_SUPPLEMENT"]) == "NEEDS_SUPPLEMENT"
    assert combine_results(["PASS", "UNKNOWN"]) == "UNKNOWN"
    assert combine_results(["NEEDS_SUPPLEMENT", "FAIL", "UNKNOWN"]) == "FAIL"
    assert combine_results([]) == "PASS"


# ── Kịch bản trên một hồ sơ thu nhỏ ───────────────────────────────────────────


class _Case:
    """Pháp lý (1 section sàng lọc + 1 thường), Tài chính (1 thường), Điều kiện và rủi ro (1 tổng hợp)."""

    def __init__(self) -> None:
        self.pages = [
            PageInfo(uuid.uuid4(), "Pháp lý"),
            PageInfo(uuid.uuid4(), "Tài chính"),
            PageInfo(uuid.uuid4(), "Điều kiện và rủi ro"),
        ]
        legal, finance, risk = (p.page_id for p in self.pages)
        self.gate = SectionInfo(uuid.uuid4(), legal, "Đăng ký doanh nghiệp", "NOT_GENERATED", True)
        self.related = SectionInfo(uuid.uuid4(), legal, "Công ty liên quan", "NOT_GENERATED")
        self.balance = SectionInfo(uuid.uuid4(), finance, "Cân đối kế toán", "NOT_GENERATED")
        self.risk = SectionInfo(uuid.uuid4(), risk, "Rủi ro", "NOT_GENERATED")
        self.sections = [self.gate, self.related, self.balance, self.risk]

    def next(self, *, force: bool = False) -> list[uuid.UUID]:
        plan = build_plan(self.pages, self.sections)
        return plan_next(self.sections, plan.phases, plan.screening_result, force_continue=force)


def test_phases():
    case = _Case()
    phases = build_plan(case.pages, case.sections).phases
    assert phases[case.gate.section_id] == 1
    assert phases[case.related.section_id] == 2
    assert phases[case.balance.section_id] == 2
    assert phases[case.risk.section_id] == 3


def test_flow_pass_runs_all_phases_in_order():
    case = _Case()
    assert case.next() == [case.gate.section_id]

    case.gate.status = "GENERATING"
    assert case.next() == []

    case.gate.status, case.gate.screening_choice = "DONE", "Đạt"
    assert case.next() == [case.related.section_id, case.balance.section_id]

    case.related.status, case.balance.status = "DONE", "GENERATING"
    assert case.next() == []

    case.balance.status = "FAILED"  # lỗi vẫn tính là xong, không treo hồ sơ
    assert case.next() == [case.risk.section_id]

    case.risk.status = "DONE"
    assert case.next() == []


def test_flow_needs_supplement_does_not_block():
    case = _Case()
    case.gate.status, case.gate.screening_choice = "DONE", "Cần bổ sung"
    assert case.next() == [case.related.section_id, case.balance.section_id]
    assert build_plan(case.pages, case.sections).blocked is False


def test_flow_fail_blocks_until_analyst_continues():
    case = _Case()
    case.gate.status, case.gate.screening_choice = "DONE", "Không đạt"
    plan = build_plan(case.pages, case.sections)
    assert plan.screening_result == "FAIL"
    assert plan.blocked is True and plan.can_continue is True
    assert case.next() == []
    assert [s.status for s in plan.steps] == ["DONE", "PARTIAL", "BLOCKED", "WAITING", "BLOCKED", "WAITING"]

    assert case.next(force=True) == [case.related.section_id, case.balance.section_id]

    # Sau khi chuyên viên cho chạy tiếp, pha 2 đã bắt đầu: không còn chặn, pha 3 tự chạy
    case.related.status = case.balance.status = "DONE"
    plan = build_plan(case.pages, case.sections)
    assert plan.blocked is False and plan.can_continue is False
    assert case.next() == [case.risk.section_id]


def test_failed_gate_section_does_not_block():
    case = _Case()
    case.gate.status = "FAILED"
    plan = build_plan(case.pages, case.sections)
    assert plan.screening_result == "UNKNOWN"
    assert plan.blocked is False
    assert case.next() == [case.related.section_id, case.balance.section_id]


def test_force_continue_waits_for_screening():
    case = _Case()
    assert case.next(force=True) == []
    case.gate.status = "GENERATING"
    assert case.next(force=True) == []


def test_template_without_screening_starts_with_phase_two():
    case = _Case()
    case.gate.is_screening = False
    assert case.next() == [case.gate.section_id, case.related.section_id, case.balance.section_id]


def test_steps_status_and_report_ready():
    case = _Case()
    for s in case.sections:
        s.status = "DONE"
    case.gate.screening_choice = "Đạt"
    steps = build_plan(case.pages, case.sections).steps
    assert [s.step for s in steps] == [1, 2, 3, 4, 5, 6]
    assert steps[1].page_ids == [case.pages[0].page_id]
    assert steps[3].page_ids == []  # không có trang Phương án vay
    assert steps[3].status == "WAITING"
    assert steps[5].status == "READY"


def test_unknown_page_follows_previous_step():
    pages = [PageInfo(uuid.uuid4(), "Pháp lý"), PageInfo(uuid.uuid4(), "Trang riêng"), PageInfo(uuid.uuid4(), "Tài chính")]
    steps = page_steps(pages)
    assert [steps[p.page_id] for p in pages] == [2, 2, 3]


def test_reception_page_is_step_one_and_phase_one():
    case = _Case()
    reception = PageInfo(uuid.uuid4(), "Kiểm tra tiếp nhận hồ sơ")
    case.pages.insert(0, reception)
    checklist = SectionInfo(uuid.uuid4(), reception.page_id, "Hồ sơ đề nghị vay", "NOT_GENERATED")
    case.sections.insert(0, checklist)

    plan = build_plan(case.pages, case.sections)
    assert plan.phases[checklist.section_id] == 1
    assert [i.section_id for i in plan.screening_items] == [case.gate.section_id]  # không tính vào kết luận
    assert plan.steps[0].page_ids == [reception.page_id] and plan.steps[0].status == "WAITING"
    assert case.next() == [checklist.section_id, case.gate.section_id]

    checklist.status, case.gate.status, case.gate.screening_choice = "DONE", "DONE", "Đạt"
    assert case.next() == [case.related.section_id, case.balance.section_id]
    assert build_plan(case.pages, case.sections).steps[0].status == "DONE"
