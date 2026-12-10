"""Giá trị cho các cột VARCHAR + CHECK của bảng `appraisal_*` (migration 0009).

Không dùng ENUM Postgres (như bảng Overview) để downgrade sạch. Sửa ở đây thì sửa cả CHECK trong migration.
"""

from __future__ import annotations

from app.core.enums import _StrEnum


class AppraisalShowCondition(_StrEnum):
    HAS_COLLATERAL = "HAS_COLLATERAL"  # chỉ hiện trang khi hồ sơ có tài sản bảo đảm


class AppraisalLayout(_StrEnum):
    SINGLE = "SINGLE"
    PERIOD = "PERIOD"
    LIST = "LIST"


class AppraisalSourceType(_StrEnum):
    SYSTEM = "SYSTEM"  # code đọc LOS/CIC/T24 theo source_key
    EXTRACT = "EXTRACT"  # AI tìm trong tài liệu
    FORMULA = "FORMULA"  # code tính lúc đọc theo formula_key
    COMMENTARY = "COMMENTARY"  # đoạn nhận xét (final_answer) của lượt điều tra; mỗi section đúng một


class AppraisalDataType(_StrEnum):
    MONEY = "MONEY"  # số nguyên, đơn vị đồng
    PERCENT = "PERCENT"  # 12.5 = 12,5%
    NUMBER = "NUMBER"
    TEXT = "TEXT"
    DATE = "DATE"  # YYYY-MM-DD
    BOOLEAN = "BOOLEAN"
    CHOICE = "CHOICE"  # một trong `options`


class AppraisalActorType(_StrEnum):
    AI = "AI"
    SYSTEM = "SYSTEM"
    USER = "USER"


class AppraisalAction(_StrEnum):
    GENERATE = "GENERATE"
    REGENERATE = "REGENERATE"
    GENERATION_FAILED = "GENERATION_FAILED"  # đầu ra `fields` sai định dạng sau khi đã nhắc sửa
    DISABLE = "DISABLE"
    ENABLE = "ENABLE"
    CREATE = "CREATE"
    EDIT = "EDIT"
    MOVE = "MOVE"
    HIDE = "HIDE"
    UNHIDE = "UNHIDE"
    REMOVE_FROM_PAGE = "REMOVE_FROM_PAGE"
    RESOLVE_CONFLICT = "RESOLVE_CONFLICT"


# Định dạng kỳ: 2019, 2020-6T, 2020-Q2 (mục 2.2 của đặc tả)
PERIOD_PATTERN = r"^[0-9]{4}(-6T|-Q[1-4])?$"
# Mã field: chữ thường không dấu, số, gạch dưới
FIELD_CODE_PATTERN = r"^[a-z][a-z0-9_]*$"
