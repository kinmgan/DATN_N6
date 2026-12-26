"""Unit test cho judgement-plan: prompt nhận xét, stage_digest, thứ tự GĐ 4, brief và CLI apply-judgement."""

from __future__ import annotations

import uuid
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.appraisal.cli import build_parser
from app.modules.appraisal.defaults import (
    CLARIFICATION_SECTION_TITLE,
    CROSS_CHECK_SECTION_TITLE,
    DEFAULT_PAGES,
    OVERALL_ASSESSMENT_SECTION_TITLE,
)
from app.modules.appraisal.dtos.appraisal_page import (
    CellView,
    CommentaryView,
    FieldView,
    FormulaInfo,
    SectionView,
)
from app.modules.appraisal.enums import AppraisalDataType, AppraisalLayout, AppraisalSourceType
from app.modules.appraisal.services.flow import (
    STAGE_LABELS,
    STAGE_SUMMARY,
    PageInfo,
    SectionInfo,
    build_plan,
    plan_next,
)
from app.modules.appraisal.services.generation_service import build_section_prompt
from app.modules.appraisal.services.page_read_service import (
    _doc_has_conclusion,
    _extract_analyst_notes,
    _render_section_digest,
)
from app.modules.appraisal.services.system_sources import SystemResult


def test_default_template_has_clarification_two_columns_and_overall_assessment():
    risk_page = next(p for p in DEFAULT_PAGES if p.title == "Điều kiện và rủi ro")
    titles = [s.title for s in risk_page.sections]
    assert titles == [
        OVERALL_ASSESSMENT_SECTION_TITLE,
        CLARIFICATION_SECTION_TITLE,
        "Điều kiện cấp tín dụng",
        CROSS_CHECK_SECTION_TITLE,
    ]

    clar = next(s for s in risk_page.sections if s.title == CLARIFICATION_SECTION_TITLE)
    assert [f.code for f in clar.fields] == ["mo_ta_rui_ro", "bien_phap_giam_thieu"]
    assert [f.name for f in clar.fields] == ["Điều đáng chú ý", "Cần gì để làm rõ hoặc giảm rủi ro"]

    assess = next(s for s in risk_page.sections if s.title == OVERALL_ASSESSMENT_SECTION_TITLE)
    assert assess.layout == AppraisalLayout.SINGLE
    assert assess.fields == ()
    assert assess.instruction and "Điểm tích cực" in assess.instruction


def test_stage4_label_and_plan_next_waits_for_other_sections_before_overall_assessment():
    assert STAGE_LABELS[STAGE_SUMMARY] == "Đánh giá & Kết luận"

    p_intake = PageInfo(uuid.uuid4(), "Kiểm tra tiếp nhận hồ sơ")
    p_screen = PageInfo(uuid.uuid4(), "Pháp lý")
    p_detail = PageInfo(uuid.uuid4(), "Tài chính")
    p_summary = PageInfo(uuid.uuid4(), "Điều kiện và rủi ro")
    pages = [p_intake, p_screen, p_detail, p_summary]

    s_intake = SectionInfo(uuid.uuid4(), p_intake.page_id, "Tiếp nhận", "DONE")
    s_screen = SectionInfo(uuid.uuid4(), p_screen.page_id, "ĐKDN", "DONE")
    s_detail = SectionInfo(uuid.uuid4(), p_detail.page_id, "CĐKT", "DONE")
    s_cc = SectionInfo(uuid.uuid4(), p_summary.page_id, CROSS_CHECK_SECTION_TITLE, "NOT_GENERATED")
    s_cond = SectionInfo(uuid.uuid4(), p_summary.page_id, "Điều kiện cấp tín dụng", "NOT_GENERATED")
    s_clar = SectionInfo(uuid.uuid4(), p_summary.page_id, CLARIFICATION_SECTION_TITLE, "NOT_GENERATED")
    s_assess = SectionInfo(uuid.uuid4(), p_summary.page_id, OVERALL_ASSESSMENT_SECTION_TITLE, "NOT_GENERATED")
    sections = [s_intake, s_screen, s_detail, s_cc, s_cond, s_clar, s_assess]

    # Khi các mục khác của GĐ 4 chưa DONE, Đánh giá tổng hợp chưa được xếp hàng
    next_ids = plan_next(build_plan(pages, sections), sections)
    assert s_assess.section_id not in next_ids
    assert set(next_ids) == {s_cc.section_id, s_cond.section_id, s_clar.section_id}

    # Khi mới xong một phần, vẫn chưa xếp hàng Đánh giá tổng hợp
    s_cc.status = "DONE"
    s_cond.status = "DONE"
    s_clar.status = "GENERATING"
    assert plan_next(build_plan(pages, sections), sections) == []

    # Khi toàn bộ mục khác của GĐ 4 đã DONE, xếp hàng Đánh giá tổng hợp
    s_clar.status = "DONE"
    assert plan_next(build_plan(pages, sections), sections) == [s_assess.section_id]


def test_build_section_prompt_meaning_guidance_and_stage_digest():
    sec_data = SimpleNamespace(
        title="KQKD (năm)",
        layout=AppraisalLayout.PERIOD,
        instruction="Nguồn: BCTC năm.",
    )
    field_extract = SimpleNamespace(
        field_id=uuid.uuid4(),
        name="Doanh thu thuần",
        source_type=AppraisalSourceType.EXTRACT,
    )
    prompt_data = build_section_prompt("Tài chính", sec_data, [field_extract], SystemResult(), None)
    assert "không kể lại" in prompt_data
    assert "3–5 câu" in prompt_data

    sec_assess = SimpleNamespace(
        title=OVERALL_ASSESSMENT_SECTION_TITLE,
        layout=AppraisalLayout.SINGLE,
        instruction="Chia rõ 3 mục.",
    )
    prompt_assess = build_section_prompt(
        "Điều kiện và rủi ro",
        sec_assess,
        [],
        SystemResult(),
        None,
        cross_check_alerts=["- [LỆCH TRỌNG YẾU] CIC vs BCTC"],
        stage_digest="## Trang: Tài chính\n- Doanh thu thuần: 100 tỷ",
    )
    assert "Dữ liệu tham khảo từ các giai đoạn trước" in prompt_assess
    assert "Doanh thu thuần: 100 tỷ" in prompt_assess
    assert "LỆCH TRỌNG YẾU" in prompt_assess
    # Mục Đánh giá tổng hợp không có bảng số liệu phía trên nên không bị gắn câu "Bảng số liệu đã hiện ngay phía trên"
    assert "Bảng số liệu đã hiện ngay phía trên" not in prompt_assess


def test_render_section_digest_keeps_formula_reason_and_skips_disabled():
    sid = uuid.uuid4()
    view = SectionView(
        section_id=sid,
        title="Hệ số",
        layout=AppraisalLayout.PERIOD,
        status="DONE",
        periods=["2025"],
        fields=[
            FieldView(
                field_id=uuid.uuid4(),
                code="hs_ros",
                name="ROS",
                source_type=AppraisalSourceType.FORMULA,
                data_type=AppraisalDataType.PERCENT,
                cells=[
                    CellView(
                        period="2025",
                        display="12,5%",
                        formula=FormulaInfo(formula_key="ros", expression="LNST / DT"),
                    )
                ],
            ),
            FieldView(
                field_id=uuid.uuid4(),
                code="hs_vong_quay_htk",
                name="Vòng quay HTK",
                source_type=AppraisalSourceType.FORMULA,
                data_type=AppraisalDataType.NUMBER,
                cells=[
                    CellView(
                        period="2025",
                        display=None,
                        formula=FormulaInfo(
                            formula_key="vong_quay_hang_ton_kho",
                            expression="GVHB / HTK",
                            reason="thiếu Hàng tồn kho",
                        ),
                    )
                ],
            ),
            FieldView(
                field_id=uuid.uuid4(),
                code="hs_disabled",
                name="Bị tắt",
                source_type=AppraisalSourceType.FORMULA,
                data_type=AppraisalDataType.NUMBER,
                disabled={"by": uuid.uuid4(), "at": "2026-12-25T10:00:00Z", "reasons": []},  # type: ignore[arg-type]
                cells=[CellView(period="2025", display="99")],
            ),
        ],
        commentary=CommentaryView(answer="Nhận xét thử nghiệm."),
    )

    with_comment = _render_section_digest(view, include_commentary=True)
    assert any("ROS: 2025: 12,5%" in line for line in with_comment)
    assert any("Không tính được (thiếu Hàng tồn kho)" in line for line in with_comment)
    assert not any("Bị tắt" in line for line in with_comment)
    assert any("Nhận xét AI: Nhận xét thử nghiệm." in line for line in with_comment)

    without_comment = _render_section_digest(view, include_commentary=False)
    assert any("ROS: 2025: 12,5%" in line for line in without_comment)
    assert not any("Nhận xét AI:" in line for line in without_comment)


def test_doc_conclusion_and_analyst_notes_extraction():
    doc = {
        "type": "doc",
        "content": [
            {"type": "appraisalSection", "attrs": {"sectionId": str(uuid.uuid4())}},
            {"type": "paragraph", "content": [{"type": "text", "text": "Cần kiểm tra lại hợp đồng đầu ra."}]},
            {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "Kết luận của chuyên viên"}]},
            {"type": "paragraph", "content": [{"type": "text", "text": "Đề xuất cho vay có điều kiện."}]},
        ],
    }
    assert _doc_has_conclusion(doc) is True
    notes = _extract_analyst_notes(doc)
    assert "Cần kiểm tra lại hợp đồng đầu ra." in notes
    assert "Kết luận của chuyên viên" in notes

    doc_custom_heading = {
        "type": "doc",
        "content": [
            {"type": "heading", "attrs": {"level": 3}, "content": [{"type": "text", "text": "kết luận & đề xuất"}]},
        ],
    }
    assert _doc_has_conclusion(doc_custom_heading) is True

    doc_no_conclusion = {
        "type": "doc",
        "content": [
            {"type": "appraisalSection", "attrs": {"sectionId": str(uuid.uuid4())}},
            {"type": "paragraph", "content": [{"type": "text", "text": "Ghi chú bình thường"}]},
        ],
    }
    assert _doc_has_conclusion(doc_no_conclusion) is False


def test_cli_parser_supports_apply_judgement():
    args = build_parser().parse_args(["apply-judgement"])
    assert args.command == "apply-judgement"


@pytest.mark.asyncio
async def test_build_brief_reads_source_cell_number_and_conclusion():
    from app.modules.appraisal.services.formulas import SourceCell
    from app.modules.appraisal.services.page_read_service import AppraisalPageReadService, _Ctx

    page_id = uuid.uuid4()
    clar_id = uuid.uuid4()
    assess_id = uuid.uuid4()
    page = SimpleNamespace(page_id=page_id, title="Điều kiện và rủi ro")
    clar_sec = SimpleNamespace(section_id=clar_id, page_id=page_id, title=CLARIFICATION_SECTION_TITLE, deleted_at=None)
    assess_sec = SimpleNamespace(
        section_id=assess_id, page_id=page_id, title=OVERALL_ASSESSMENT_SECTION_TITLE, deleted_at=None
    )

    ctx = _Ctx(
        workspace_id=uuid.uuid4(),
        active=[(page, clar_sec), (page, assess_sec)],  # type: ignore[list-item]
        sections={clar_id: clar_sec, assess_id: assess_sec},  # type: ignore[dict-item]
        fields={},
        picks={},
        runs={},
        disabled={},
        values={},
        fingerprint="fp",
        lookup={
            ("so_tien_de_nghi", None): SourceCell(Decimal("50000000000"), disabled=False),
            ("thoi_han_vay", None): SourceCell(Decimal("12"), disabled=False),
        },
        text_lookup={"ten_doanh_nghiep": "Dohaco", "muc_dich_vay": "Bổ sung vốn lưu động"},
    )

    svc = AppraisalPageReadService(session=None)  # type: ignore[arg-type]
    svc._view = lambda _ctx, _sec: SectionView(  # type: ignore[method-assign]
        section_id=clar_id,
        title=CLARIFICATION_SECTION_TITLE,
        layout=AppraisalLayout.LIST,
        status="DONE",
        row_count=2,
    )
    svc._latest_page_docs = AsyncMock(  # type: ignore[method-assign]
        return_value={
            page_id: {
                "type": "doc",
                "content": [
                    {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "Kết luận của chuyên viên"}]}
                ],
            }
        }
    )

    brief = await svc._build_brief(ctx.workspace_id, ctx)
    assert brief.company_name == "Dohaco"
    assert brief.requested_amount is not None and "50.000.000.000" in brief.requested_amount
    assert brief.loan_term_months == "12 tháng"
    assert brief.loan_purpose == "Bổ sung vốn lưu động"
    assert brief.clarification_count == 2
    assert brief.clarification_section_id == clar_id
    assert brief.assessment_section_id == assess_id
    assert brief.has_conclusion is True
