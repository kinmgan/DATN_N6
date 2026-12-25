"""Hệ số FORMULA (mục 2.6c): từng formula_key, kỳ trước, lý do "Không tính được"."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.modules.appraisal.catalog import FORMULA_KEYS
from app.modules.appraisal.services.display import format_display
from app.modules.appraisal.services.formulas import SourceCell, compute_formula, previous_period

D = Decimal


def _lookup(data: dict[tuple[str, str | None], Decimal | None], disabled: set[str] = frozenset()):
    def fn(code: str, period: str | None):
        if (code, period) not in data:
            return None
        return SourceCell(data[(code, period)], code in disabled)

    return fn


NAMES = {
    "doanh_thu_thuan": "Doanh thu thuần",
    "loi_nhuan_sau_thue": "LNST",
    "von_chu_so_huu": "Vốn CSH",
    "tong_tai_san": "Tổng tài sản",
    "loi_nhuan_gop": "LN gộp",
    "chi_phi_ban_hang": "CP bán hàng",
    "chi_phi_quan_ly": "CP quản lý",
    "tai_san_ngan_han": "TSNH",
    "no_ngan_han": "Nợ NH",
    "no_phai_tra": "Nợ phải trả",
    "tong_nguon_von": "Tổng nguồn vốn",
    "gia_von_hang_ban": "Giá vốn",
    "hang_ton_kho": "Hàng tồn kho",
    "phai_thu_ngan_han": "Phải thu NH",
    "von_tu_co": "Vốn tự có",
    "tong_nhu_cau_von": "Tổng nhu cầu vốn",
    "tong_gia_tri_tsbd": "Tổng giá trị TSBĐ",
    "so_tien_de_nghi": "Số tiền đề nghị",
}
VALUES = {code: D(100 + i * 10) for i, code in enumerate(NAMES)}
FULL = {(code, "2025"): v for code, v in VALUES.items()} | {
    ("doanh_thu_thuan", "2024"): D(100),
    ("loi_nhuan_sau_thue", "2024"): D(-50),
}


def v(code: str) -> Decimal:
    return VALUES[code]


EXPECTED = {
    "tang_truong_doanh_thu": (v("doanh_thu_thuan") - 100) / 100 * 100,
    "tang_truong_loi_nhuan": (v("loi_nhuan_sau_thue") + 50) / 50 * 100,
    "ros": v("loi_nhuan_sau_thue") / v("doanh_thu_thuan") * 100,
    "roe": v("loi_nhuan_sau_thue") / v("von_chu_so_huu") * 100,
    "roa": v("loi_nhuan_sau_thue") / v("tong_tai_san") * 100,
    "bien_loi_nhuan_gop": v("loi_nhuan_gop") / v("doanh_thu_thuan") * 100,
    "ty_le_chi_phi": (v("chi_phi_ban_hang") + v("chi_phi_quan_ly")) / v("doanh_thu_thuan") * 100,
    "thanh_toan_ngan_han": v("tai_san_ngan_han") / v("no_ngan_han"),
    "he_so_no": v("no_phai_tra") / v("tong_tai_san") * 100,
    "don_bay": v("no_phai_tra") / v("von_chu_so_huu"),
    "tu_tai_tro": v("von_chu_so_huu") / v("tong_nguon_von") * 100,
    "vong_quay_hang_ton_kho": v("gia_von_hang_ban") / v("hang_ton_kho"),
    "vong_quay_phai_thu": v("doanh_thu_thuan") / v("phai_thu_ngan_han"),
    "vong_quay_von_luu_dong": v("doanh_thu_thuan") / v("tai_san_ngan_han"),
    "ty_le_von_tu_co": v("von_tu_co") / v("tong_nhu_cau_von") * 100,
    "ty_le_bao_dam": v("tong_gia_tri_tsbd") / v("so_tien_de_nghi") * 100,
}


def test_every_catalog_formula_has_an_expected_value():
    # Các rule đối chiếu chéo (`is_cross_check=True`) được kiểm thử riêng trong `test_appraisal_cross_checks.py`
    assert {f.key for f in FORMULA_KEYS if not f.is_cross_check} == set(EXPECTED)


@pytest.mark.parametrize("key", sorted(EXPECTED))
def test_each_formula_key(key):
    result = compute_formula(key, "2025", _lookup(FULL), NAMES)
    assert result.reason is None
    assert result.value == EXPECTED[key]


def test_previous_period_same_kind():
    assert previous_period("2025") == "2024"
    assert previous_period("2026-6T") == "2025-6T"
    assert previous_period("2026-Q1") == "2025-Q4"
    assert previous_period("2026-Q3") == "2026-Q2"
    assert previous_period(None) is None


def test_growth_uses_same_kind_period_and_abs_denominator():
    data = {("doanh_thu_thuan", "2026-6T"): D(150), ("doanh_thu_thuan", "2025-6T"): D(100)}
    assert compute_formula("tang_truong_doanh_thu", "2026-6T", _lookup(data), NAMES).value == D(50)
    # Kỳ năm không được dùng làm kỳ trước của kỳ 6 tháng
    data[("doanh_thu_thuan", "2025")] = D(1)
    data.pop(("doanh_thu_thuan", "2025-6T"))
    assert compute_formula("tang_truong_doanh_thu", "2026-6T", _lookup(data), NAMES).value is None


def test_reasons_missing_zero_and_disabled():
    r = compute_formula("ros", "2025", _lookup({("loi_nhuan_sau_thue", "2025"): D(1)}), NAMES)
    assert r.value is None and "Doanh thu thuần" in r.reason and "2025" in r.reason

    data = {("loi_nhuan_sau_thue", "2025"): D(1), ("doanh_thu_thuan", "2025"): D(0)}
    assert "mẫu số bằng 0" in compute_formula("ros", "2025", _lookup(data), NAMES).reason

    data[("doanh_thu_thuan", "2025")] = D(10)
    r = compute_formula("ros", "2025", _lookup(data, disabled={"doanh_thu_thuan"}), NAMES)
    assert r.value is None and "vô hiệu hóa" in r.reason

    no_prev = compute_formula("tang_truong_doanh_thu", "2025", _lookup({("doanh_thu_thuan", "2025"): D(1)}), NAMES)
    assert no_prev.value is None and "2024" in no_prev.reason

    r = compute_formula("ros", "2025", _lookup({}), {})
    assert r.value is None and "thiếu" in r.reason


def test_unknown_formula_key():
    assert compute_formula("khong_co", "2025", _lookup({}), NAMES).value is None


def test_display_format():
    assert format_display("MONEY", None, D(16288678181)) == "16.288.678.181 đ"
    assert format_display("MONEY", None, D(-1234000)) == "-1.234.000 đ"
    assert format_display("PERCENT", None, D("12.5")) == "12,5%"
    assert format_display("NUMBER", None, D("3.2")) == "3,2"
    assert format_display("BOOLEAN", "true", None) == "Có"
    assert format_display("DATE", "2025-12-31", None) == "31/12/2025"
    assert format_display("TEXT", None, None) is None
