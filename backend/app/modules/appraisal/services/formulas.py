"""Tính field FORMULA lúc đọc (mục 2.6c của đặc tả) và các rule đối chiếu chéo. Hàm thuần, không đụng CSDL.

Mỗi hệ số tính theo từng kỳ bằng số cuối kỳ. Hệ số tăng trưởng so với kỳ cùng loại liền trước.
Rule đối chiếu chéo (`spec.is_cross_check`) tự chọn kỳ BCTC gần nhất (hoặc kỳ năm gần nhất),
tính độ lệch và gắn cờ `CROSS_CHECK_WARNING` / `CROSS_CHECK_MISMATCH` kèm chuỗi `detail`.
Thiếu số, chia cho 0 hoặc field gốc bị vô hiệu hóa thì trả lý do "Không tính được".
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.modules.appraisal.catalog import FORMULA_KEYS_BY_KEY, FormulaKeySpec
from app.modules.appraisal.enums import AppraisalDataType
from app.modules.appraisal.services.display import format_display

_PERIOD_RE = re.compile(r"^(\d{4})(?:-(6T|Q([1-4])))?$")

FLAG_CROSS_CHECK_WARNING = "CROSS_CHECK_WARNING"
FLAG_CROSS_CHECK_MISMATCH = "CROSS_CHECK_MISMATCH"
CIC_BCTC_MIN_DIFF_VND = Decimal("500000000")


@dataclass(frozen=True, slots=True)
class SourceCell:
    """Giá trị của một field gốc ở một kỳ (None = chưa có số)."""

    number: Decimal | None
    disabled: bool = False


@dataclass(frozen=True, slots=True)
class FormulaResult:
    value: Decimal | None
    reason: str | None = None
    flags: tuple[str, ...] = ()
    detail: str | None = None
    display_override: str | None = None


# (mã field gốc, kỳ) -> ô; mã không có trong template thì không có khóa nào mang mã đó
Lookup = Callable[[str, str | None], SourceCell | None]
TextLookup = Callable[[str], str | None]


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


def period_sort_key(period: str) -> tuple[int, int, int] | None:
    """Khóa sắp xếp kỳ: `(năm, tháng_cuối, ưu_tiên_bctc_năm)`. BCTC năm `YYYY` ưu tiên hơn `YYYY-Q4`."""
    m = _PERIOD_RE.match(period)
    if m is None:
        return None
    year, suffix, quarter = int(m.group(1)), m.group(2), m.group(3)
    if suffix is None:
        return (year, 12, 1)
    if suffix == "6T":
        return (year, 6, 0)
    return (year, int(quarter) * 3, 0)


def latest_period(periods: Iterable[str], *, annual_only: bool = False) -> str | None:
    """Chọn kỳ mới nhất hợp lệ. `annual_only=True`: chỉ xét kỳ năm đầy đủ `YYYY`."""
    best: tuple[tuple[int, int, int], str] | None = None
    for p in periods:
        key = period_sort_key(p)
        if key is None:
            continue
        if annual_only and key[2] != 1:
            continue
        if best is None or key > best[0]:
            best = (key, p)
    return best[1] if best is not None else None


def _ratio(numerator: Decimal, denominator: Decimal) -> Decimal | None:
    if denominator == 0:
        return None
    return numerator / denominator


def _fmt_money(amount: Decimal) -> str:
    return format_display(AppraisalDataType.MONEY, None, amount) or str(amount)


def _fmt_pct(pct: Decimal) -> str:
    sign = "+" if pct > 0 else ""
    return f"{sign}{format_display(AppraisalDataType.PERCENT, None, pct) or f'{pct}%'}"


def _fmt_signed_money(amount: Decimal) -> str:
    sign = "+" if amount > 0 else ""
    return f"{sign}{_fmt_money(amount)}"


def _fmt_date_str(raw: str | None) -> str | None:
    if not raw:
        return None
    return format_display(AppraisalDataType.DATE, raw, None) or raw


def _pick_period(
    codes: Sequence[str],
    available_periods: Mapping[str, Sequence[str]] | None,
    *,
    annual_only: bool = False,
) -> str | None:
    if not available_periods:
        return None
    pool: set[str] = set()
    for code in codes:
        pool.update(available_periods.get(code) or ())
    return latest_period(pool, annual_only=annual_only)


def _compute_cross_check(
    spec: FormulaKeySpec,
    lookup: Lookup,
    names: Mapping[str, str],
    available_periods: Mapping[str, Sequence[str]] | None,
    text_lookup: TextLookup | None,
) -> FormulaResult:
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

    match spec.key:
        case "chenh_lech_du_no_cic_bctc":
            cic, cic_why = get("tong_du_no_cic", None)
            if cic is None:
                return FormulaResult(None, f"Không tính được: {cic_why} (chưa có dữ liệu CIC)")

            bctc_period = _pick_period(("vay_ngan_han", "vay_dai_han", "no_phai_tra"), available_periods)
            if bctc_period is None:
                return FormulaResult(None, "Không tính được: thiếu số liệu vay trên BCTC")

            st_cell = lookup("vay_ngan_han", bctc_period)
            lt_cell = lookup("vay_dai_han", bctc_period)
            if st_cell is not None and st_cell.disabled:
                return FormulaResult(None, f"Không tính được: {label('vay_ngan_han')} đã bị vô hiệu hóa")
            if lt_cell is not None and lt_cell.disabled:
                return FormulaResult(None, f"Không tính được: {label('vay_dai_han')} đã bị vô hiệu hóa")

            st_val = st_cell.number if st_cell is not None else None
            lt_val = lt_cell.number if lt_cell is not None else None
            # Doanh nghiệp có thể không có vay dài hạn (hoặc ngắn hạn) trên BCTC -> coi là 0 nếu kỳ đó có số nợ
            liab_cell = lookup("no_phai_tra", bctc_period)
            has_period_anchor = st_val is not None or lt_val is not None or (
                liab_cell is not None and not liab_cell.disabled and liab_cell.number is not None
            )
            if not has_period_anchor:
                return FormulaResult(
                    None, f"Không tính được: thiếu {label('vay_ngan_han')} và {label('vay_dai_han')} kỳ {bctc_period}"
                )

            vay_bctc = (st_val or Decimal(0)) + (lt_val or Decimal(0))
            cic_date = _fmt_date_str(text_lookup("ngay_bao_cao_cic") if text_lookup else None)
            cic_tag = f"CIC ({cic_date})" if cic_date else "CIC"

            if vay_bctc == 0:
                if cic == 0:
                    return FormulaResult(
                        Decimal(0),
                        detail=f"{cic_tag}: 0 đ vs BCTC (kỳ {bctc_period}): 0 đ · Khớp",
                    )
                flag = (
                    FLAG_CROSS_CHECK_MISMATCH
                    if abs(cic) > CIC_BCTC_MIN_DIFF_VND
                    else FLAG_CROSS_CHECK_WARNING
                )
                return FormulaResult(
                    None,
                    flags=(flag,),
                    detail=f"{cic_tag}: {_fmt_money(cic)} vs BCTC (kỳ {bctc_period}): 0 đ · CIC ghi nhận dư nợ nhưng BCTC = 0",
                    display_override="Lệch (BCTC = 0)",
                )

            diff = cic - vay_bctc
            pct = (diff / vay_bctc) * 100
            flags: tuple[str, ...] = ()
            if abs(pct) > Decimal(10) and abs(diff) > CIC_BCTC_MIN_DIFF_VND:
                flags = (FLAG_CROSS_CHECK_MISMATCH,)
            elif abs(pct) > Decimal(5):
                flags = (FLAG_CROSS_CHECK_WARNING,)
            detail = (
                f"{cic_tag}: {_fmt_money(cic)} vs BCTC (kỳ {bctc_period}): {_fmt_money(vay_bctc)} "
                f"· Lệch {_fmt_signed_money(diff)} ({_fmt_pct(pct)})"
            )
            return FormulaResult(pct, flags=flags, detail=detail)

        case "ty_le_dong_tien_t24_doanh_thu":
            t24, t24_why = get("doanh_so_ghi_co_12t", None)
            if t24 is None:
                return FormulaResult(None, f"Không tính được: {t24_why}")
            annual = _pick_period(("doanh_thu_thuan",), available_periods, annual_only=True)
            if annual is None:
                return FormulaResult(None, "Không tính được: thiếu Doanh thu thuần (BCTC năm)")
            rev, rev_why = get("doanh_thu_thuan", annual)
            if rev is None:
                return FormulaResult(None, f"Không tính được: {rev_why}")
            if rev == 0:
                return FormulaResult(None, "Không tính được: mẫu số bằng 0")
            pct = (t24 / rev) * 100
            flags = ()
            if pct < Decimal(15) or pct > Decimal(150):
                flags = (FLAG_CROSS_CHECK_MISMATCH,)
            elif pct < Decimal(30) or pct > Decimal(130):
                flags = (FLAG_CROSS_CHECK_WARNING,)
            detail = (
                f"Ghi có T24 (12T): {_fmt_money(t24)} vs Doanh thu thuần (năm {annual}): {_fmt_money(rev)} "
                f"· Tỷ lệ {format_display(AppraisalDataType.PERCENT, None, pct)}"
            )
            return FormulaResult(pct, flags=flags, detail=detail)

        case "chenh_lech_von_dieu_le_los_dkdn":
            los_val, los_why = get("von_dieu_le_los", None)
            dkdn_val, dkdn_why = get("von_dieu_le_dkdn", None)
            missing = [w for w in (los_why, dkdn_why) if w]
            if missing:
                return FormulaResult(None, "Không tính được: " + "; ".join(missing))
            assert los_val is not None and dkdn_val is not None
            if dkdn_val == 0:
                if los_val == 0:
                    return FormulaResult(Decimal(0), detail="LOS: 0 đ vs ĐKDN: 0 đ · Khớp")
                return FormulaResult(
                    None,
                    flags=(FLAG_CROSS_CHECK_MISMATCH,),
                    detail=f"LOS: {_fmt_money(los_val)} vs ĐKDN: 0 đ · Khác nhau",
                    display_override="Lệch (ĐKDN = 0)",
                )
            diff = los_val - dkdn_val
            pct = (diff / dkdn_val) * 100
            flags = (FLAG_CROSS_CHECK_MISMATCH,) if diff != 0 else ()
            detail = (
                f"LOS: {_fmt_money(los_val)} vs ĐKDN: {_fmt_money(dkdn_val)} "
                f"· Lệch {_fmt_signed_money(diff)} ({_fmt_pct(pct)})"
            )
            return FormulaResult(pct, flags=flags, detail=detail)

        case "chenh_lech_tai_san_nguon_von":
            bctc_period = _pick_period(("tong_tai_san", "tong_nguon_von"), available_periods)
            if bctc_period is None:
                return FormulaResult(None, "Không tính được: thiếu số liệu Cân đối kế toán")
            assets, a_why = get("tong_tai_san", bctc_period)
            sources, s_why = get("tong_nguon_von", bctc_period)
            missing = [w for w in (a_why, s_why) if w]
            if missing:
                return FormulaResult(None, "Không tính được: " + "; ".join(missing))
            assert assets is not None and sources is not None
            if assets == 0:
                return FormulaResult(None, "Không tính được: mẫu số bằng 0")
            diff = assets - sources
            pct = (diff / assets) * 100
            flags = ()
            if abs(pct) > Decimal("0.5"):
                flags = (FLAG_CROSS_CHECK_MISMATCH,)
            elif abs(pct) > Decimal("0.1"):
                flags = (FLAG_CROSS_CHECK_WARNING,)
            detail = (
                f"Kỳ {bctc_period} · Tổng tài sản: {_fmt_money(assets)} vs Tổng nguồn vốn: {_fmt_money(sources)} "
                f"· Lệch {_fmt_signed_money(diff)} ({_fmt_pct(pct)})"
            )
            return FormulaResult(pct, flags=flags, detail=detail)

        case "tang_truong_doanh_thu_ke_hoach":
            plan_rev, p_why = get("doanh_thu_ke_hoach", None)
            if plan_rev is None:
                return FormulaResult(None, f"Không tính được: {p_why}")
            annual = _pick_period(("doanh_thu_thuan",), available_periods, annual_only=True)
            if annual is None:
                return FormulaResult(None, "Không tính được: thiếu Doanh thu thuần (BCTC năm)")
            actual_rev, a_why = get("doanh_thu_thuan", annual)
            if actual_rev is None:
                return FormulaResult(None, f"Không tính được: {a_why}")
            if actual_rev == 0:
                return FormulaResult(None, "Không tính được: mẫu số bằng 0")
            diff = plan_rev - actual_rev
            pct = (diff / abs(actual_rev)) * 100
            flags = ()
            if pct > Decimal(50):
                flags = (FLAG_CROSS_CHECK_MISMATCH,)
            elif pct > Decimal(30) or pct < Decimal(-20):
                flags = (FLAG_CROSS_CHECK_WARNING,)
            detail = (
                f"Kế hoạch: {_fmt_money(plan_rev)} vs Thực hiện (năm {annual}): {_fmt_money(actual_rev)} "
                f"· Tăng trưởng {_fmt_pct(pct)}"
            )
            return FormulaResult(pct, flags=flags, detail=detail)

    raise KeyError(spec.key)


def compute_formula(
    formula_key: str,
    period: str | None,
    lookup: Lookup,
    names: Mapping[str, str],
    *,
    available_periods: Mapping[str, Sequence[str]] | None = None,
    text_lookup: TextLookup | None = None,
) -> FormulaResult:
    """Tính một hệ số hoặc rule đối chiếu chéo. `names`: mã field gốc -> tên hiển thị (dùng cho lý do)."""
    spec = FORMULA_KEYS_BY_KEY.get(formula_key)
    if spec is None:
        return FormulaResult(None, "Hệ số không còn trong danh mục")

    if spec.is_cross_check:
        return _compute_cross_check(spec, lookup, names, available_periods, text_lookup)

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
