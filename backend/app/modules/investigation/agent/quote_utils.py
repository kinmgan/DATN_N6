"""Tiện ích chuẩn hóa văn bản, so khớp quote và trích số kiểu Việt Nam.

Dùng chung cho `parser.py` (sửa `quote_snippet` lệch nguyên văn) và `verifier.py` (kiểm chứng số liệu).
Chỉ xử lý chuỗi thuần, không gọi LLM.
"""

from __future__ import annotations

import difflib
import re
import unicodedata

_WS_RE = re.compile(r"\s+")
_NUMBER_RE = re.compile(r"\d[\d.,]*\d|\d")
_CITATION_MARKER_RE = re.compile(r"\[\d+(?:\s*[,;-]\s*\d+)*\]")
_LINE_SPLIT_RE = re.compile(r"(?<=[.!?;])\s+|\n+|\s{3,}")

# Các hệ số quy đổi đơn vị (đồng <-> nghìn/triệu/tỷ) khi so khớp số.
_SCALES = (1.0, 1e3, 1e6, 1e9, 1e-3, 1e-6, 1e-9)


def normalize_text(text: str) -> str:
    """Chuẩn hóa Unicode NFC, hạ chữ thường, gộp khoảng trắng để so khớp nguyên văn."""
    if not text:
        return ""
    return _WS_RE.sub(" ", unicodedata.normalize("NFC", text)).strip().lower()


def is_verbatim(snippet: str, source: str) -> bool:
    """`snippet` có phải đoạn liên tục của `source` (sau chuẩn hóa) hay không."""
    norm_snippet = normalize_text(snippet)
    return bool(norm_snippet) and norm_snippet in normalize_text(source)


def parse_vn_number(raw: str) -> float | None:
    """Phân tích số dạng VN/EN: `1.234.567`, `1,234,567`, `12,5`, `12.5`, `1.234,56`."""
    token = raw.strip().strip(".,")
    if not token or not any(ch.isdigit() for ch in token):
        return None
    has_dot, has_comma = "." in token, "," in token
    try:
        if has_dot and has_comma:
            decimal_sep = "." if token.rfind(".") > token.rfind(",") else ","
            thousand_sep = "," if decimal_sep == "." else "."
            return float(token.replace(thousand_sep, "").replace(decimal_sep, "."))
        if has_dot or has_comma:
            sep = "." if has_dot else ","
            parts = token.split(sep)
            groups_ok = all(len(p) == 3 for p in parts[1:])
            if len(parts) > 2 or (groups_ok and len(parts[0]) <= 3 and len(parts[1]) == 3):
                return float("".join(parts))
            return float(token.replace(sep, "."))
        return float(token)
    except ValueError:
        return None


def extract_numbers(text: str) -> list[float]:
    """Trích mọi số trong `text` (đã bỏ ký hiệu trích dẫn `[n]`)."""
    cleaned = _CITATION_MARKER_RE.sub(" ", text or "")
    values: list[float] = []
    for match in _NUMBER_RE.finditer(cleaned):
        val = parse_vn_number(match.group(0))
        if val is not None:
            values.append(val)
    return values


def extract_numbers_with_tolerance(text: str) -> list[tuple[float, float]]:
    """Như `extract_numbers`, kèm sai số tuyệt đối cho phép theo chính số chữ số được viết ra.

    "132,66" chỉ được lệch 0,01; "1.632" chỉ được lệch 1. Sai số theo phần trăm làm số tự đặt trùng ngẫu nhiên
    với một số nào đó trong bảng dài.
    """
    cleaned = _CITATION_MARKER_RE.sub(" ", text or "")
    values: list[tuple[float, float]] = []
    for match in _NUMBER_RE.finditer(cleaned):
        val = parse_vn_number(match.group(0))
        if val is None:
            continue
        token = match.group(0).strip(".,")
        tail = re.split(r"[.,]", token)[-1] if re.search(r"[.,]", token) else ""
        decimals = len(tail) if tail and val != int(val) else 0
        # ",00" / ",0": phần thập phân bằng 0 vẫn là chữ số được viết ra
        if tail and val == int(val) and len(tail) != 3:
            decimals = len(tail)
        values.append((val, 10.0**-decimals))
    return values


def is_trivial_number(value: float) -> bool:
    """Số 'vô hại' không cần kiểm chứng: năm (1900-2100), ngày/tháng/số thứ tự nhỏ."""
    if value == int(value):
        iv = int(value)
        if 1900 <= iv <= 2100:
            return True
        if 0 <= iv <= 31:
            return True
    return False


def number_in(
    value: float, candidates: list[float], *, rel_tol: float = 0.005, abs_tol: float | None = None
) -> bool:
    """`value` có khớp (cho phép quy đổi nghìn/triệu/tỷ) với số nào trong `candidates`.

    Có `abs_tol` thì dùng sai số tuyệt đối (theo số chữ số được viết ra) thay cho `rel_tol`.
    """
    if abs_tol is not None:
        limit = abs_tol * (1 + 1e-9)
        return any(abs(cand * scale - value) <= limit for cand in candidates for scale in _SCALES)
    for cand in candidates:
        for scale in _SCALES:
            scaled = cand * scale
            if scaled == value or (value != 0 and abs(scaled - value) / abs(value) <= rel_tol):
                return True
    return False


def line_containing_number(source: str, value: float) -> str | None:
    """Dòng/câu nguyên văn đầu tiên của `source` chứa số `value` (khớp chặt, có quy đổi đơn vị)."""
    for line in (ln.strip() for ln in _LINE_SPLIT_RE.split(source or "") if ln and ln.strip()):
        if number_in(value, extract_numbers(line), rel_tol=1e-9):
            return line
    return None


def best_matching_line(snippet: str, source: str, *, min_ratio: float = 0.5) -> str | None:
    """Tìm câu/dòng của `source` giống `snippet` nhất.

    Ưu tiên dòng có độ giống chuỗi cao; nếu không đạt ngưỡng, thử dòng chứa cùng các con số
    với `snippet`. Trả `None` nếu không tìm được dòng đáng tin.
    """
    lines = [ln.strip() for ln in _LINE_SPLIT_RE.split(source or "") if ln and ln.strip()]
    if not lines:
        return None
    norm_snippet = normalize_text(snippet)

    best_line, best_ratio = None, 0.0
    for line in lines:
        ratio = difflib.SequenceMatcher(None, norm_snippet, normalize_text(line)).ratio()
        if ratio > best_ratio:
            best_line, best_ratio = line, ratio
    if best_line is not None and best_ratio >= min_ratio:
        return best_line

    snippet_nums = [n for n in extract_numbers(snippet) if not is_trivial_number(n)]
    if snippet_nums:
        for line in lines:
            line_nums = extract_numbers(line)
            if all(number_in(n, line_nums, rel_tol=1e-9) for n in snippet_nums):
                return line
    return None


def repair_quote_snippet(snippet: str, source_quote: str) -> str:
    """Đưa `quote_snippet` về đoạn nguyên văn của chunk khi LLM tóm tắt/chèn `...`.

    - Rỗng hoặc đã nguyên văn -> giữ nguyên (rỗng để nơi gọi tự điền quote mặc định).
    - Lệch -> thay bằng dòng/câu gần nhất của chunk; nếu không tìm được thì giữ nguyên.
    """
    snippet = (snippet or "").strip()
    if not snippet or not source_quote or is_verbatim(snippet, source_quote):
        return snippet
    # Thử bỏ dấu '...' / '…' rồi kiểm tra từng đoạn con
    pieces = [p.strip() for p in re.split(r"\.{3,}|…", snippet) if p.strip()]
    if len(pieces) > 1:
        longest = max(pieces, key=len)
        if is_verbatim(longest, source_quote):
            return longest
    return best_matching_line(snippet, source_quote) or snippet
