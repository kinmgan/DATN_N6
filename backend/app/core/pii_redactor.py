"""Che giấu PII & dữ liệu nhạy cảm (secrets, CCCD, SĐT VN, Email, STK) cho Logs & Langfuse.

Thiết kế non-intrusive:
- Chỉ áp dụng tại 2 ranh giới đầu ra: Application Logging (`app/core/logging.py`)
  và Observability (`app/infrastructure/observability/telemetry.py`).
- Không can thiệp vào luồng dữ liệu nghiệp vụ / RAG / LLM On-premise để giữ nguyên
  100% độ chính xác suy luận, đối chiếu chéo và trích dẫn bằng chứng.
- Kết hợp key-based redaction (cho dict/JSON) và context-aware Regex (cho text tự do)
  nhằm tránh tuyệt đối false-positive trên số tiền BCTC, MST doanh nghiệp, ngày tháng.
"""

from __future__ import annotations

import re
from typing import Any

REDACTED_SECRET = "[REDACTED_SECRET]"
REDACTED_JWT = "[REDACTED_JWT]"
REDACTED_ACCOUNT = "[REDACTED_ACCOUNT]"

# ---- Key-based rules (sau khi normalize: lower + replace "-" -> "_") --------

_SECRET_EXACT_KEYS: frozenset[str] = frozenset(
    {
        "password",
        "passwd",
        "hashed_password",
        "password_hash",
        "secret",
        "secret_key",
        "client_secret",
        "api_key",
        "apikey",
        "access_token",
        "refresh_token",
        "id_token",
        "auth_token",
        "bearer_token",
        "authorization",
        "cookie",
        "set_cookie",
        "jwt",
        "private_key",
        "langfuse_secret_key",
        "minio_secret_key",
        "dms_r2_secret_access_key",
    }
)

_SECRET_KEY_SUFFIXES: tuple[str, ...] = (
    "_password",
    "_passwd",
    "_secret",
    "_secret_key",
    "_api_key",
    "_access_token",
    "_refresh_token",
    "_auth_token",
    "_private_key",
)

_ACCOUNT_KEYS: frozenset[str] = frozenset(
    {
        "account_no",
        "account_number",
        "bank_account",
        "bank_account_no",
        "stk",
        "so_tai_khoan",
    }
)

_CCCD_KEYS: frozenset[str] = frozenset(
    {
        "cccd",
        "cmnd",
        "so_cccd",
        "so_cmnd",
        "id_number",
        "identity_number",
        "citizen_id",
        "national_id",
    }
)

_PHONE_KEYS: frozenset[str] = frozenset(
    {
        "phone",
        "phone_number",
        "mobile",
        "mobile_number",
        "sdt",
        "so_dien_thoai",
        "tel",
        "telephone",
    }
)

_EMAIL_KEYS: frozenset[str] = frozenset({"email", "email_address"})

# ---- Compiled Regex patterns cho chuỗi văn bản tự do -----------------------

# 1. Bearer JWT hoặc chuỗi JWT độc lập (header.payload.signature)
_RE_BEARER_JWT = re.compile(
    r"\bBearer\s+[A-Za-z0-9\-_]{10,}\.[A-Za-z0-9\-_]{10,}\.[A-Za-z0-9\-_]{10,}\b",
    re.IGNORECASE,
)
_RE_RAW_JWT = re.compile(
    r"\beyJ[A-Za-z0-9\-_]{10,}\.[A-Za-z0-9\-_]{10,}\.[A-Za-z0-9\-_]{10,}\b"
)

# 2. Inline secret assignment trong log text (vd: password=abc, api_key: xyz)
_RE_INLINE_SECRET = re.compile(
    r"(?i)\b(password|passwd|api[_-]?key|secret[_-]?key|access[_-]?token|refresh[_-]?token|authorization)"
    r"(\s*[:=]\s*)(['\"]?)([^\s,;'\")\}\]]+)\3"
)

# 3. Email
_RE_EMAIL = re.compile(
    r"\b([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b"
)

# 4. Số tài khoản ngân hàng (BẮT BUỘC đi kèm từ khóa ngữ cảnh để không đụng MST/BCTC)
_RE_CONTEXT_ACCOUNT = re.compile(
    r"(?i)\b(STK|số\s+tài\s+khoản|tài\s+khoản\s+(?:số|ngân\s+hàng)|account[_\s]?no(?:mber)?)"
    r"(\s*[:#\-]?\s*)(\d{8,16})(?!\d)"
)

# 5. CCCD / CMND có từ khóa ngữ cảnh (9 hoặc 12 số)
_RE_CONTEXT_CCCD = re.compile(
    r"(?i)\b(CCCD|CMND|căn\s+cước(?:\s+công\s+dân)?|chứng\s+minh(?:\s+nhân\s+dân)?|số\s+ĐDCN)"
    r"((?:\s+(?:số|cũ|mới))?\s*[:#\-]?\s*)(\d{9}|\d{12})(?!\d)"
)

# 6. CCCD 12 số độc lập chuẩn hành chính VN: mã tỉnh 001..096 + 9 chữ số.
# Luôn bắt đầu bằng '0' nên không bao giờ khớp số tiền BCTC (vd: 250000000000.00).
# Lookahead `(?!(?:\d|[.,]\d))` chặn số thập phân/hàng nghìn nhưng vẫn khớp khi cuối câu có dấu `.` hoặc `,`.
_RE_STANDALONE_CCCD = re.compile(
    r"(?<![\d.,/\-])(?:00[1-9]|0[1-8]\d|09[0-6])\d{9}(?!(?:\d|[.,]\d))"
)

# 7. Số điện thoại Việt Nam (đầu 03x/05x/07x/08x/09x hoặc +84/84, hỗ trợ phân cách khoảng trắng/./-)
_RE_VN_PHONE = re.compile(
    r"(?<![\d.,/\-])(?:\+84[\s.\-]?|84[\s.\-]?|0)(?:3[2-9]|5[25689]|7[06-9]|8[1-9]|9[0-9])(?:[\s.\-]?\d){7}(?!(?:\d|[.,]\d))"
)

# Đơn vị tiền tệ đi ngay sau số (dùng để loại trừ false-positive với số tiền)
_RE_TRAILING_CURRENCY = re.compile(r"^\s*(?:vnd|vnđ|đồng|đ\b|usd|tỷ|triệu|nghìn)", re.IGNORECASE)


def is_redaction_enabled() -> bool:
    """Đọc trạng thái bật/tắt PII redaction từ Settings (fail-safe mặc định True)."""
    try:
        from app.core.config import get_settings

        return bool(get_settings().pii_redaction_enabled)
    except Exception:
        return True


def _normalize_key(key: str) -> str:
    return key.strip().lower().replace("-", "_")


def _is_secret_key(norm_key: str) -> bool:
    if norm_key in _SECRET_EXACT_KEYS:
        return True
    return any(norm_key.endswith(suffix) for suffix in _SECRET_KEY_SUFFIXES)


def _mask_keep_last(value: str, keep: int = 4, fallback: str = REDACTED_ACCOUNT) -> str:
    cleaned = value.strip()
    if len(cleaned) <= keep:
        return fallback
    return ("*" * (len(cleaned) - keep)) + cleaned[-keep:]


def _mask_cccd(digits: str) -> str:
    cleaned = re.sub(r"\D", "", digits)
    if len(cleaned) < 4:
        return "[CCCD:****]"
    return f"[CCCD:****{cleaned[-4:]}]"


def _mask_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    if len(digits) < 7:
        return "[REDACTED_PHONE]"
    prefix = "+84" if raw.strip().startswith("+84") else digits[:3]
    return f"{prefix}****{digits[-3:]}"


def _mask_email(raw: str) -> str:
    return _RE_EMAIL.sub(r"\1***@\2", raw)


def _redact_by_key(norm_key: str, value: Any) -> tuple[bool, Any]:
    """Trả về `(matched, redacted_value)` nếu key thuộc nhóm nhạy cảm."""
    if _is_secret_key(norm_key):
        return True, REDACTED_SECRET
    if value is None:
        return False, value

    str_val = str(value)
    if norm_key in _ACCOUNT_KEYS:
        return True, _mask_keep_last(str_val, keep=4, fallback=REDACTED_ACCOUNT)
    if norm_key in _CCCD_KEYS:
        return True, _mask_cccd(str_val)
    if norm_key in _PHONE_KEYS:
        return True, _mask_phone(str_val)
    if norm_key in _EMAIL_KEYS:
        return True, _mask_email(str_val)
    return False, value


def redact_text(text: str) -> str:
    """Che giấu PII và secrets trong chuỗi văn bản tự do (fail-safe)."""
    if not text or not isinstance(text, str):
        return text
    try:
        out = _RE_BEARER_JWT.sub(f"Bearer {REDACTED_JWT}", text)
        out = _RE_RAW_JWT.sub(REDACTED_JWT, out)
        out = _RE_INLINE_SECRET.sub(
            lambda m: f"{m.group(1)}{m.group(2)}{m.group(3)}{REDACTED_SECRET}{m.group(3)}",
            out,
        )
        out = _RE_EMAIL.sub(r"\1***@\2", out)
        out = _RE_CONTEXT_ACCOUNT.sub(
            lambda m: f"{m.group(1)}{m.group(2)}{_mask_keep_last(m.group(3), keep=4)}",
            out,
        )
        out = _RE_CONTEXT_CCCD.sub(
            lambda m: f"{m.group(1)}{m.group(2)}{_mask_cccd(m.group(3))}",
            out,
        )

        def _replace_standalone_cccd(m: re.Match[str]) -> str:
            tail = out[m.end() : m.end() + 12]
            if _RE_TRAILING_CURRENCY.match(tail):
                return m.group(0)
            return _mask_cccd(m.group(0))

        out = _RE_STANDALONE_CCCD.sub(_replace_standalone_cccd, out)

        def _replace_phone(m: re.Match[str]) -> str:
            raw = m.group(0)
            tail = out[m.end() : m.end() + 12]
            if _RE_TRAILING_CURRENCY.match(tail):
                return raw
            digits = re.sub(r"\D", "", raw)
            # SĐT VN hợp lệ: 10 số (đầu 0) hoặc 11 số (đầu 84/+84)
            if (raw.startswith("0") and len(digits) != 10) or (
                raw.startswith(("84", "+84")) and len(digits) != 11
            ):
                return raw
            return _mask_phone(raw)

        out = _RE_VN_PHONE.sub(_replace_phone, out)
        return out
    except Exception:
        return text


def redact_value(value: Any, *, key: str | None = None, max_depth: int = 8) -> Any:
    """Duyệt đệ quy cấu trúc dữ liệu (dict/list/tuple/set/str) để che giấu PII/secrets.

    - Giữ nguyên kiểu dữ liệu nguyên thủy (int, float, bool, None) khi không nằm dưới
      key nhạy cảm để không phá vỡ schema số liệu tài chính.
    - Giới hạn `max_depth` để tránh vòng lặp vô hạn với cấu trúc lồng sâu.
    """
    try:
        if key is not None:
            matched, redacted = _redact_by_key(_normalize_key(key), value)
            if matched:
                return redacted

        if value is None or isinstance(value, (bool, int, float)):
            return value
        if isinstance(value, str):
            return redact_text(value)
        if max_depth <= 0:
            return value

        next_depth = max_depth - 1
        if isinstance(value, dict):
            return {
                k: redact_value(v, key=str(k) if isinstance(k, str) else None, max_depth=next_depth)
                for k, v in value.items()
            }
        if isinstance(value, list):
            return [redact_value(item, max_depth=next_depth) for item in value]
        if isinstance(value, tuple):
            return tuple(redact_value(item, max_depth=next_depth) for item in value)
        if isinstance(value, set):
            return {redact_value(item, max_depth=next_depth) for item in value}
        return value
    except Exception:
        return value
