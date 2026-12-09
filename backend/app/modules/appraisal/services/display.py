"""Định dạng hiển thị giá trị theo kiểu Việt Nam (mục 2.6b): `16.288.678.181 đ`, `12,5%`."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from app.modules.appraisal.enums import AppraisalDataType


def _vn(number: Decimal, places: int) -> str:
    q = number.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    text = f"{abs(q):,.{places}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if places:
        text = text.rstrip("0").rstrip(",")
    return ("-" if q < 0 else "") + text


def format_display(data_type: str, value_text: str | None, value_number: Decimal | None) -> str | None:
    if value_number is not None:
        if data_type == AppraisalDataType.MONEY:
            return f"{_vn(value_number, 0)} đ"
        if data_type == AppraisalDataType.PERCENT:
            return f"{_vn(value_number, 2)}%"
        return _vn(value_number, 2)
    if value_text is None or value_text == "":
        return None
    if data_type == AppraisalDataType.BOOLEAN:
        return "Có" if value_text == "true" else "Không"
    if data_type == AppraisalDataType.DATE and len(value_text) == 10 and value_text[4] == "-":
        y, m, d = value_text.split("-")
        return f"{d}/{m}/{y}"
    return value_text
