"""Phòng thủ prompt injection gián tiếp: bọc dữ liệu tool trong thẻ phân định dữ liệu / mệnh lệnh.

Nội dung OCR của tài liệu hồ sơ do doanh nghiệp vay nộp và dữ liệu hệ thống ngoài là **dữ liệu không tin cậy**.
Chúng được bọc trong thẻ `<DU_LIEU_TAI_LIEU>`; SYSTEM_PROMPT quy định mọi câu mang tính mệnh lệnh nằm
trong thẻ này không được thực thi.

Kho tri thức (`search_knowledge`) do ngân hàng quản lý nên được bọc thẻ riêng `<CAM_NANG_NOI_BO>`: agent được
áp dụng phương pháp, quy trình, công thức trong đó, nhưng vẫn không đổi vai trò hay vượt quy tắc bảo mật.
"""

from __future__ import annotations

import json
import re
from typing import Any

UNTRUSTED_TAG = "DU_LIEU_TAI_LIEU"
KNOWLEDGE_TAG = "CAM_NANG_NOI_BO"

# Tool trả về nội dung bên ngoài (tài liệu, hệ thống ngoài) -> cần bọc thẻ dữ liệu không tin cậy.
UNTRUSTED_TOOLS: frozenset[str] = frozenset(
    {"list_documents", "search_documents", "query_cic", "query_t24"}
)
# Tool trả về cẩm nang nội bộ của ngân hàng -> bọc thẻ cẩm nang.
KNOWLEDGE_TOOLS: frozenset[str] = frozenset({"search_knowledge", "read_handbook"})

_TAG_RE = re.compile(rf"<\s*(/?)\s*({UNTRUSTED_TAG}|{KNOWLEDGE_TAG})", flags=re.IGNORECASE)


def neutralize_tag(text: str) -> str:
    """Vô hiệu hóa mọi thẻ mở/đóng `DU_LIEU_TAI_LIEU`, `CAM_NANG_NOI_BO` có sẵn trong dữ liệu (chống thoát thẻ)."""
    return _TAG_RE.sub(lambda m: f"＜{m.group(1)}{m.group(2)}", text)


def wrap_untrusted_tool_content(tool_name: str, content: Any, *, is_error: bool = False) -> str:
    """Serialize kết quả tool thành chuỗi gửi cho LLM; bọc thẻ nếu tool trả dữ liệu không tin cậy."""
    payload = json.dumps(content, ensure_ascii=False, default=str)
    if is_error:
        return payload
    if tool_name in KNOWLEDGE_TOOLS:
        tag = KNOWLEDGE_TAG
    elif tool_name in UNTRUSTED_TOOLS:
        tag = UNTRUSTED_TAG
    else:
        return payload
    return f'<{tag} nguon="{tool_name}">\n{neutralize_tag(payload)}\n</{tag}>'
