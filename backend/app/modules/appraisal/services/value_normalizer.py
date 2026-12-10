"""Chuẩn hóa giá trị AI trả về theo kiểu field và kiểm khớp số với đoạn trích (mục 2.6b của đặc tả).

Hàm thuần, không đụng CSDL. Nguyên tắc: sai kiểu thì ô không có giá trị và gắn cờ, KHÔNG đoán.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.modules.appraisal.enums import AppraisalDataType

FLAG_SOURCE_MISMATCH = "SOURCE_MISMATCH"
FLAG_FORMAT_ERROR = "FORMAT_ERROR"
FLAG_CITATION_DROPPED = "CITATION_DROPPED"

NUMERIC_TYPES = (AppraisalDataType.MONEY, AppraisalDataType.PERCENT, AppraisalDataType.NUMBER)

# Tiền: số nguyên; chỉ chấp nhận đuôi ".0"/".00" ("1.000" có thể là một nghìn nên bị loại)
_MONEY_RE = re.compile(r"^-?\d+(\.0{1,2})?$")
_DECIMAL_RE = re.compile(r"^-?\d+(\.\d+)?$")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_NOT_FOUND = {"", "null", "none"}

# Một con số trong đoạn trích: có thể có ngoặc hoặc dấu trừ dính liền
_TOKEN_RE = re.compile(r"(?P<open>\(\s*)?(?P<minus>(?<![\w.,])[-−])?(?P<num>\d(?:[\d.,]*\d)?)(?P<close>\s*\))?")
_VN_NUMBER_RE = re.compile(r"^(\d{1,3}(\.\d{3})+|\d+)(,\d+)?$")
_EN_NUMBER_RE = re.compile(r"^(\d{1,3}(,\d{3})+|\d+)(\.\d+)?$")
_MONEY_SCALES = (Decimal(1), Decimal(1_000), Decimal(1_000_000), Decimal(1_000_000_000))
_MIN_SCALED_DIGITS = 3  # tránh "16 tỷ" khớp bừa với số 16 bất kỳ trong đoạn trích


# BCTC ghi giá vốn và chi phí trong ngoặc (khoản giảm trừ) nhưng giá trị của ô là số dương
_DEDUCTION_CODE_PREFIXES = ("gia_von", "chi_phi")


def is_deduction_field(code: str) -> bool:
    return code.startswith(_DEDUCTION_CODE_PREFIXES)


@dataclass(frozen=True, slots=True)
class NormalizedValue:
    value_text: str | None = None
    value_number: Decimal | None = None
    error: bool = False


def normalize(data_type: str, raw: str | None, options: Sequence[str] = ()) -> NormalizedValue:
    """Chuyển chuỗi AI (hoặc hệ thống) trả về thành giá trị lưu DB. Không tìm thấy -> rỗng, không lỗi."""
    text = (raw or "").strip()
    if text.lower() in _NOT_FOUND:
        return NormalizedValue()

    kind = str(data_type)
    if kind == AppraisalDataType.MONEY:
        if not _MONEY_RE.match(text):
            return NormalizedValue(error=True)
        return NormalizedValue(value_number=Decimal(text.split(".")[0]))

    if kind in (AppraisalDataType.PERCENT, AppraisalDataType.NUMBER):
        if kind == AppraisalDataType.PERCENT:
            text = text.removesuffix("%").strip()
        if not _DECIMAL_RE.match(text):
            return NormalizedValue(error=True)
        return NormalizedValue(value_number=Decimal(text))

    if kind == AppraisalDataType.DATE:
        if not _ISO_DATE_RE.match(text):
            return NormalizedValue(error=True)
        try:
            date.fromisoformat(text)
        except ValueError:
            return NormalizedValue(error=True)
        return NormalizedValue(value_text=text)

    if kind == AppraisalDataType.BOOLEAN:
        lowered = text.lower()
        if lowered not in ("true", "false"):
            return NormalizedValue(error=True)
        return NormalizedValue(value_text=lowered)

    if kind == AppraisalDataType.CHOICE:
        for option in options:
            if option.strip().casefold() == text.casefold():
                return NormalizedValue(value_text=option)
        return NormalizedValue(error=True)

    return NormalizedValue(value_text=text)


def _readings(token: str) -> list[tuple[Decimal, int]]:
    """Các cách đọc một con số (kiểu Việt Nam và kiểu Anh): `(giá trị, số chữ số thập phân)`."""
    readings: list[tuple[Decimal, int]] = []
    for pattern, thousands, point in ((_VN_NUMBER_RE, ".", ","), (_EN_NUMBER_RE, ",", ".")):
        if not pattern.match(token):
            continue
        plain = token.replace(thousands, "").replace(point, ".")
        decimals = len(plain.split(".")[1]) if "." in plain else 0
        reading = (Decimal(plain), decimals)
        if reading not in readings:
            readings.append(reading)
    return readings


def _token_matches(target: Decimal, value: Decimal, decimals: int, scales: Sequence[Decimal], exact: bool) -> bool:
    unit = Decimal(1).scaleb(-decimals)
    significant = len(value.as_tuple().digits)
    for scale in scales:
        diff = abs(target / scale - value)
        if diff == 0:
            return True
        if scale == 1:
            # Cùng đơn vị: tiền phải đúng từng đồng; % và số cho phép làm tròn chữ số cuối
            if not exact and diff <= unit / 2:
                return True
        elif significant >= _MIN_SCALED_DIGITS and diff < unit:
            return True
    return False


def matches_source(number: Decimal, snippets: Sequence[str], data_type: str, *, deduction: bool = False) -> bool:
    """True nếu giá trị xuất hiện trong ít nhất một đoạn trích (đồng, nghìn, triệu, tỷ; ngoặc = âm).

    Đoạn trích rỗng -> False. Số âm chỉ khớp con số viết âm và ngược lại.
    `deduction=True` (giá vốn, chi phí): số dương khớp thêm con số trong ngoặc, không khớp số có dấu trừ.
    """
    is_money = str(data_type) == AppraisalDataType.MONEY
    scales = _MONEY_SCALES if is_money else (Decimal(1),)
    target = abs(number)
    for snippet in snippets:
        for match in _TOKEN_RE.finditer(snippet or ""):
            minus = bool(match.group("minus"))
            bracketed = bool(match.group("open") and match.group("close"))
            as_deduction = deduction and bracketed and not minus and number > 0
            if number != 0 and (minus or bracketed) != (number < 0) and not as_deduction:
                continue
            for value, decimals in _readings(match.group("num")):
                if _token_matches(target, value, decimals, scales, exact=is_money):
                    return True
    return False
