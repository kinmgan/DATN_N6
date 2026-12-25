"""Unit test cho 5 rule đối chiếu chéo (compute-on-read) và bơm sai lệch vào prompt AI GĐ 4."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from app.modules.appraisal.catalog import FORMULA_KEYS_BY_KEY
from app.modules.appraisal.defaults import CROSS_CHECK_SECTION_TITLE, DEFAULT_PAGES
from app.modules.appraisal.enums import AppraisalLayout
from app.modules.appraisal.models.template import AppraisalSection
from app.modules.appraisal.services.formulas import (
    FLAG_CROSS_CHECK_MISMATCH,
    FLAG_CROSS_CHECK_WARNING,
    SourceCell,
    compute_formula,
    latest_period,
)
from app.modules.appraisal.services.generation_service import build_section_prompt
from app.modules.appraisal.services.system_sources import SystemResult


def _lookup_from(data: dict[tuple[str, str | None], SourceCell]):
    return lambda code, at: data.get((code, at))


def _periods_from(data: dict[tuple[str, str | None], SourceCell]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for code, period in data:
        if period is not None:
            out.setdefault(code, []).append(period)
    return out


_NAMES = {
    "tong_du_no_cic": "Tổng dư nợ tại các TCTD",
    "vay_ngan_han": "Vay và nợ thuê tài chính ngắn hạn",
    "vay_dai_han": "Vay và nợ thuê tài chính dài hạn",
    "no_phai_tra": "Nợ phải trả",
    "doanh_so_ghi_co_12t": "Doanh số ghi có 12 tháng",
    "doanh_thu_thuan": "Doanh thu thuần",
    "von_dieu_le_los": "Vốn điều lệ",
    "von_dieu_le_dkdn": "Vốn điều lệ theo ĐKDN",
    "tong_tai_san": "Tổng tài sản",
    "tong_nguon_von": "Tổng nguồn vốn",
    "doanh_thu_ke_hoach": "Doanh thu kế hoạch",
}


class TestPeriodResolution:
    def test_latest_period_prefers_interim_over_prior_year(self) -> None:
        assert latest_period(["2024", "2025", "2026-6T"]) == "2026-6T"

    def test_latest_period_prefers_audited_year_over_q4(self) -> None:
        assert latest_period(["2025-Q4", "2025"]) == "2025"

    def test_latest_period_annual_only_ignores_interim(self) -> None:
        assert latest_period(["2024", "2025", "2026-6T", "2026-Q3"], annual_only=True) == "2025"


class TestCicVsBctcDebt:
    def test_mismatch_when_cic_exceeds_bctc_over_10_pct_and_500m(self) -> None:
        data = {
            ("tong_du_no_cic", None): SourceCell(Decimal("45000000000")),
            ("vay_ngan_han", "2025"): SourceCell(Decimal("20000000000")),
            ("vay_dai_han", "2025"): SourceCell(Decimal("10000000000")),
            ("vay_ngan_han", "2024"): SourceCell(Decimal("18000000000")),
        }
        res = compute_formula(
            "chenh_lech_du_no_cic_bctc",
            None,
            _lookup_from(data),
            _NAMES,
            available_periods=_periods_from(data),
            text_lookup={"ngay_bao_cao_cic": "2026-12-20"}.get,
        )
        assert res.value == Decimal("50")
        assert res.flags == (FLAG_CROSS_CHECK_MISMATCH,)
        assert res.detail is not None
        assert "20/12/2026" in res.detail
        assert "kỳ 2025" in res.detail

    def test_warning_when_diff_between_5_and_10_pct(self) -> None:
        data = {
            ("tong_du_no_cic", None): SourceCell(Decimal("32400000000")),
            ("vay_ngan_han", "2026-6T"): SourceCell(Decimal("30000000000")),
        }
        res = compute_formula(
            "chenh_lech_du_no_cic_bctc",
            None,
            _lookup_from(data),
            _NAMES,
            available_periods=_periods_from(data),
        )
        assert res.value == Decimal("8")
        assert res.flags == (FLAG_CROSS_CHECK_WARNING,)
        assert res.detail is not None and "2026-6T" in res.detail

    def test_no_flag_when_small_absolute_diff_under_500m(self) -> None:
        data = {
            ("tong_du_no_cic", None): SourceCell(Decimal("1200000000")),
            ("vay_ngan_han", "2025"): SourceCell(Decimal("1000000000")),
        }
        res = compute_formula(
            "chenh_lech_du_no_cic_bctc",
            None,
            _lookup_from(data),
            _NAMES,
            available_periods=_periods_from(data),
        )
        # 20% nhưng lệch tuyệt đối 200tr <= 500tr -> chỉ WARNING, không MISMATCH
        assert res.flags == (FLAG_CROSS_CHECK_WARNING,)

    def test_bctc_zero_debt_but_cic_positive_flags_mismatch(self) -> None:
        data = {
            ("tong_du_no_cic", None): SourceCell(Decimal("5000000000")),
            ("vay_ngan_han", "2025"): SourceCell(Decimal("0")),
        }
        res = compute_formula(
            "chenh_lech_du_no_cic_bctc",
            None,
            _lookup_from(data),
            _NAMES,
            available_periods=_periods_from(data),
        )
        assert res.value is None
        assert res.reason is None
        assert res.flags == (FLAG_CROSS_CHECK_MISMATCH,)
        assert res.display_override == "Lệch (BCTC = 0)"

    def test_disabled_source_returns_cannot_compute_without_flag(self) -> None:
        data = {
            ("tong_du_no_cic", None): SourceCell(Decimal("45000000000")),
            ("vay_ngan_han", "2025"): SourceCell(Decimal("20000000000"), disabled=True),
        }
        res = compute_formula(
            "chenh_lech_du_no_cic_bctc",
            None,
            _lookup_from(data),
            _NAMES,
            available_periods=_periods_from(data),
        )
        assert res.value is None
        assert res.flags == ()
        assert res.reason is not None and "vô hiệu hóa" in res.reason


class TestOtherCrossCheckRules:
    def test_t24_vs_revenue_uses_latest_annual_ignoring_interim(self) -> None:
        data = {
            ("doanh_so_ghi_co_12t", None): SourceCell(Decimal("10000000000")),
            ("doanh_thu_thuan", "2025"): SourceCell(Decimal("100000000000")),
            ("doanh_thu_thuan", "2026-6T"): SourceCell(Decimal("50000000000")),
        }
        res = compute_formula(
            "ty_le_dong_tien_t24_doanh_thu",
            None,
            _lookup_from(data),
            _NAMES,
            available_periods=_periods_from(data),
        )
        assert res.value == Decimal("10")
        assert res.flags == (FLAG_CROSS_CHECK_MISMATCH,)
        assert res.detail is not None and "năm 2025" in res.detail

    def test_charter_capital_los_vs_dkdn_any_diff_flags_mismatch(self) -> None:
        data = {
            ("von_dieu_le_los", None): SourceCell(Decimal("25000000000")),
            ("von_dieu_le_dkdn", None): SourceCell(Decimal("20000000000")),
        }
        res = compute_formula("chenh_lech_von_dieu_le_los_dkdn", None, _lookup_from(data), _NAMES)
        assert res.value == Decimal("25")
        assert res.flags == (FLAG_CROSS_CHECK_MISMATCH,)

    def test_assets_vs_equity_liabilities_mismatch(self) -> None:
        data = {
            ("tong_tai_san", "2025"): SourceCell(Decimal("100000000000")),
            ("tong_nguon_von", "2025"): SourceCell(Decimal("98000000000")),
        }
        res = compute_formula(
            "chenh_lech_tai_san_nguon_von",
            None,
            _lookup_from(data),
            _NAMES,
            available_periods=_periods_from(data),
        )
        assert res.value == Decimal("2")
        assert res.flags == (FLAG_CROSS_CHECK_MISMATCH,)

    def test_planned_revenue_growth_over_50_pct_flags_mismatch(self) -> None:
        data = {
            ("doanh_thu_ke_hoach", None): SourceCell(Decimal("180000000000")),
            ("doanh_thu_thuan", "2025"): SourceCell(Decimal("100000000000")),
            ("doanh_thu_thuan", "2026-6T"): SourceCell(Decimal("60000000000")),
        }
        res = compute_formula(
            "tang_truong_doanh_thu_ke_hoach",
            None,
            _lookup_from(data),
            _NAMES,
            available_periods=_periods_from(data),
        )
        assert res.value == Decimal("80")
        assert res.flags == (FLAG_CROSS_CHECK_MISMATCH,)
        assert res.detail is not None and "năm 2025" in res.detail


class TestDefaultsAndPromptInjection:
    def test_default_template_has_long_term_debt_and_cross_check_section(self) -> None:
        fin_page = next(p for p in DEFAULT_PAGES if p.title == "Tài chính")
        bs_sec = next(s for s in fin_page.sections if s.title == "Cân đối kế toán (năm)")
        assert any(f.code == "vay_dai_han" for f in bs_sec.fields)

        risk_page = next(p for p in DEFAULT_PAGES if p.title == "Điều kiện và rủi ro")
        assert risk_page.sections[0].title == CROSS_CHECK_SECTION_TITLE
        assert risk_page.sections[0].instruction is None
        keys = [f.formula_key for f in risk_page.sections[0].fields]
        assert len(keys) == 5
        assert all(FORMULA_KEYS_BY_KEY[k].is_cross_check for k in keys if k is not None)

    def test_build_section_prompt_injects_cross_check_alerts(self) -> None:
        section = AppraisalSection(
            section_id=uuid.uuid4(),
            page_id=uuid.uuid4(),
            title="Rủi ro và biện pháp giảm thiểu",
            layout=AppraisalLayout.LIST,
            instruction="Nguồn: toàn bộ hồ sơ.",
            position=2,
        )
        alerts = [
            "- [LỆCH TRỌNG YẾU] Chênh lệch dư nợ CIC và vay trên BCTC: CIC: 45 tỷ vs BCTC: 30 tỷ · Lệch +15 tỷ (+50%)"
        ]
        prompt = build_section_prompt("Điều kiện và rủi ro", section, [], SystemResult(), None, alerts)
        assert "Các sai lệch hệ thống đã tự động phát hiện" in prompt
        assert "LỆCH TRỌNG YẾU" in prompt
        assert "45 tỷ" in prompt


@pytest.mark.parametrize(
    "key",
    [
        "chenh_lech_du_no_cic_bctc",
        "ty_le_dong_tien_t24_doanh_thu",
        "chenh_lech_von_dieu_le_los_dkdn",
        "chenh_lech_tai_san_nguon_von",
        "tang_truong_doanh_thu_ke_hoach",
    ],
)
def test_all_cross_check_specs_registered(key: str) -> None:
    spec = FORMULA_KEYS_BY_KEY[key]
    assert spec.is_cross_check is True
