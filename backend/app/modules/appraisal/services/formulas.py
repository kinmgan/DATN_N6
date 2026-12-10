"""Tính field FORMULA lúc đọc (mục 2.6c của đặc tả). Hàm thuần, không đụng CSDL.

Mỗi hệ số tính theo từng kỳ bằng số cuối kỳ. Hệ số tăng trưởng so với kỳ cùng loại liền trước.
Thiếu số, chia cho 0 hoặc field gốc bị vô hiệu hóa thì trả lý do "Không tính được".
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal

from app.modules.appraisal.catalog import FORMULA_KEYS_BY_KEY
from app.modules.appraisal.enums import AppraisalDataType

_PERIOD_RE = re.compile(r"^(\d{4})(?:-(6T|Q([1-4])))?$")


@dataclass(frozen=True, slots=True)
class SourceCell:
    """Giá trị của một field gốc ở một kỳ (None = chưa có số)."""

    number: Decimal | None
    disabled: bool = False


@dataclass(frozen=True, slots=True)
class FormulaResult:
    value: Decimal | None
    reason: str | None = None


# (mã field gốc, kỳ) -> ô; mã không có trong template thì không có khóa nào mang mã đó
Lookup = Callable[[str, str | None], SourceCell | None]


def previous_period(period: str | None) -> str | None:
    """Kỳ cùng loại liền trước: `2025`→`2024`, `2026-6T`→`2025-6T`, `2026-Q1`→`2025-Q4`, `2026-Q3`→`2026-Q2`."""
    if period is None:
        return None
    m = _PERIOD_RE.match(period)
    if m is None:
        return None
    year, suffix, quarter = int(m.group(1)), m.group(2), m.group(3)
    if suffix is None:
        return str(year - 1)
    if suffix == "6T":
        return f"{year - 1}-6T"
    q = int(quarter)
    return f"{year - 1}-Q4" if q == 1 else f"{year}-Q{q - 1}"


def _ratio(numerator: Decimal, denominator: Decimal) -> Decimal | None:
    if denominator == 0:
        return None
    return numerator / denominator


def compute_formula(
    formula_key: str,
    period: str | None,
    lookup: Lookup,
    names: Mapping[str, str],
) -> FormulaResult:
    """Tính một hệ số ở một kỳ. `names`: mã field gốc -> tên hiển thị (dùng cho lý do)."""
    spec = FORMULA_KEYS_BY_KEY.get(formula_key)
    if spec is None:
        return FormulaResult(None, "Hệ số không còn trong danh mục")

    def label(code: str) -> str:
        return names.get(code, code)

    def get(code: str, at: str | None) -> tuple[Decimal | None, str | None]:
        cell = lookup(code, at)
        if cell is None:
            if code not in names:
                return None, f"thiếu {label(code)}"
            return None, f"thiếu {label(code)}" + (f" kỳ {at}" if at else "")
        if cell.disabled:
            return None, f"{label(code)} đã bị vô hiệu hóa"
        if cell.number is None:
            return None, f"thiếu {label(code)}" + (f" kỳ {at}" if at else "")
        return cell.number, None

    values: dict[str, Decimal] = {}
    missing: list[str] = []
    for code in spec.source_field_codes:
        number, why = get(code, period)
        if number is None:
            missing.append(why or label(code))
        else:
            values[code] = number

    previous: Decimal | None = None
    if spec.requires_previous_period:
        prev_period = previous_period(period)
        if prev_period is None:
            return FormulaResult(None, "Không tính được: không xác định được kỳ trước")
        previous, why = get(spec.source_field_codes[0], prev_period)
        if previous is None:
            missing.append(why or label(spec.source_field_codes[0]))

    if missing:
        return FormulaResult(None, "Không tính được: " + "; ".join(missing))

    result: Decimal | None
    if spec.requires_previous_period:
        current = values[spec.source_field_codes[0]]
        assert previous is not None
        # Chia cho |kỳ trước| để lãi từ âm sang dương không cho tốc độ tăng trưởng âm
        result = _ratio(current - previous, abs(previous))
    else:
        result = _ratio(*_operands(formula_key, values))
    if result is None:
        return FormulaResult(None, "Không tính được: mẫu số bằng 0")
    if spec.data_type == AppraisalDataType.PERCENT:
        result *= 100
    return FormulaResult(result)


def _operands(formula_key: str, v: Mapping[str, Decimal]) -> tuple[Decimal, Decimal]:
    """(tử số, mẫu số) của các hệ số không cần kỳ trước."""
    match formula_key:
        case "ros":
            return v["loi_nhuan_sau_thue"], v["doanh_thu_thuan"]
        case "roe":
            return v["loi_nhuan_sau_thue"], v["von_chu_so_huu"]
        case "roa":
            return v["loi_nhuan_sau_thue"], v["tong_tai_san"]
        case "bien_loi_nhuan_gop":
            return v["loi_nhuan_gop"], v["doanh_thu_thuan"]
        case "ty_le_chi_phi":
            return v["chi_phi_ban_hang"] + v["chi_phi_quan_ly"], v["doanh_thu_thuan"]
        case "thanh_toan_ngan_han":
            return v["tai_san_ngan_han"], v["no_ngan_han"]
        case "he_so_no":
            return v["no_phai_tra"], v["tong_tai_san"]
        case "don_bay":
            return v["no_phai_tra"], v["von_chu_so_huu"]
        case "tu_tai_tro":
            return v["von_chu_so_huu"], v["tong_nguon_von"]
        case "vong_quay_hang_ton_kho":
            return v["gia_von_hang_ban"], v["hang_ton_kho"]
        case "vong_quay_phai_thu":
            return v["doanh_thu_thuan"], v["phai_thu_ngan_han"]
        case "vong_quay_von_luu_dong":
            return v["doanh_thu_thuan"], v["tai_san_ngan_han"]
        case "ty_le_von_tu_co":
            return v["von_tu_co"], v["tong_nhu_cau_von"]
        case "ty_le_bao_dam":
            return v["tong_gia_tri_tsbd"], v["so_tien_de_nghi"]
    raise KeyError(formula_key)
