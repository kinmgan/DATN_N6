"""Phòng thủ prompt injection gián tiếp: bọc dữ liệu tool trong thẻ phân định dữ liệu / mệnh lệnh.

Nội dung OCR của tài liệu hồ sơ do doanh nghiệp vay nộp và dữ liệu hệ thống ngoài là **dữ liệu không tin cậy**.
Chúng được bọc trong thẻ `<DU_LIEU_TAI_LIEU>`; SYSTEM_PROMPT quy định mọi câu mang tính mệnh lệnh nằm
trong thẻ này không được thực thi.
"""

from __future__ import annotations

import json
import re
from typing import Any

UNTRUSTED_TAG = "DU_LIEU_TAI_LIEU"

# Tool trả về nội dung bên ngoài (tài liệu, hệ thống ngoài) -> cần bọc thẻ.
UNTRUSTED_TOOLS: frozenset[str] = frozenset(
    {"list_documents", "search_documents", "search_knowledge", "query_cic", "query_t24"}
)

_TAG_RE = re.compile(rf"<\s*(/?)\s*{UNTRUSTED_TAG}", flags=re.IGNORECASE)


def neutralize_tag(text: str) -> str:
    """Vô hiệu hóa mọi thẻ `<DU_LIEU_TAI_LIEU` / `</DU_LIEU_TAI_LIEU` có sẵn trong dữ liệu (chống thoát thẻ)."""
    return _TAG_RE.sub(lambda m: f"＜{m.group(1)}{UNTRUSTED_TAG}", text)


def wrap_untrusted_tool_content(tool_name: str, content: Any, *, is_error: bool = False) -> str:
    """Serialize kết quả tool thành chuỗi gửi cho LLM; bọc thẻ nếu tool trả dữ liệu không tin cậy."""
    payload = json.dumps(content, ensure_ascii=False, default=str)
    if is_error or tool_name not in UNTRUSTED_TOOLS:
        return payload
    return f'<{UNTRUSTED_TAG} nguon="{tool_name}">\n{neutralize_tag(payload)}\n</{UNTRUSTED_TAG}>'
