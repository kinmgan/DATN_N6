"""Quản lý context của agent: gọn dữ liệu tool gửi cho LLM và giữ request dưới trần context window.

Mọi xử lý diễn ra **trước khi** append vào `state.messages`; message đã gửi không bao giờ bị sửa
(giữ prefix cache của vLLM). `ToolResult.content` gốc không bị biến đổi nên trace và citation
vẫn có đủ trường.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Collection, Sequence
from typing import Any

from app.modules.investigation.agent.state import AgentState

# Đo trên trace eval: tiếng Việt kèm UUID khoảng 2,0–2,4 ký tự/token. Lấy 2 để ước lượng dư.
CHARS_PER_TOKEN = 2
# Số token tối thiểu còn trống thì mới đáng mở thêm một vòng gọi tool.
MIN_TOOL_ROUND_TOKENS = 4000
# Số đoạn trích giữ lại ở mỗi lần search khi phải cắt vào phần dự phòng.
MIN_KEPT_RESULTS = 3

_SEARCH_TOOLS = frozenset({"search_documents", "search_knowledge"})
_SEARCH_DROP_FIELDS = frozenset({"content_id", "distance", "source_scope", "document_type"})

DUPLICATE_NOTE = "Đã trả ở kết quả tìm kiếm trước, xem nội dung theo chunk_id này."
NO_NEW_RESULTS_MESSAGE = (
    "Không có đoạn trích mới: mọi kết quả đều đã có ở trên. Đừng lặp lại truy vấn tương tự."
)


def build_llm_view(tool_name: str, content: Any, seen_chunk_ids: Collection[str]) -> Any:
    """Bản sao gọn của kết quả tool để gửi cho LLM (không biến đổi `content` gốc)."""
    if not isinstance(content, dict):
        return content

    if tool_name == "list_documents":
        return {
            key: [
                {k: v for k, v in doc.items() if k != "content_id"} if isinstance(doc, dict) else doc
                for doc in value
            ]
            if isinstance(value, list)
            else value
            for key, value in content.items()
        }

    if tool_name not in _SEARCH_TOOLS or not isinstance(content.get("results"), list):
        return content

    results: list[Any] = []
    new_count = 0
    for item in content["results"]:
        if not isinstance(item, dict):
            results.append(item)
            continue
        chunk_id = item.get("chunk_id")
        if chunk_id in seen_chunk_ids:
            results.append({"chunk_id": chunk_id, "note": DUPLICATE_NOTE})
            continue
        new_count += 1
        results.append({k: v for k, v in item.items() if k not in _SEARCH_DROP_FIELDS})

    view = {**content, "results": results}
    if results and new_count == 0:
        view["message"] = NO_NEW_RESULTS_MESSAGE
    return view


def estimate_tokens(text: str) -> int:
    return len(text) // CHARS_PER_TOKEN


def _message_chars(message: dict[str, Any]) -> int:
    chars = len(str(message.get("content") or ""))
    if message.get("tool_calls"):
        chars += len(json.dumps(message["tool_calls"], ensure_ascii=False))
    return chars


def estimate_context_tokens(state: AgentState, tool_specs: Sequence[dict[str, Any]]) -> int:
    """Ước lượng số token của request kế tiếp.

    Ưu tiên `usage.prompt_tokens` của lần gọi trước cộng phần message nối thêm sau đó; nếu nhà cung
    cấp không trả usage (hoặc run vừa nạp từ checkpoint) thì quy đổi toàn bộ từ số ký tự.
    """
    if state.last_prompt_tokens > 0:
        new_messages = state.messages[state.measured_messages :]
        return state.last_prompt_tokens + sum(map(_message_chars, new_messages)) // CHARS_PER_TOKEN
    chars = sum(map(_message_chars, state.messages))
    chars += len(json.dumps(list(tool_specs), ensure_ascii=False))
    return chars // CHARS_PER_TOKEN


def fit_search_view(
    tool_name: str,
    view: Any,
    *,
    measure: Callable[[Any], int],
    soft_tokens: int,
    hard_tokens: int,
) -> tuple[Any, set[str]]:
    """Bỏ nguyên đoạn trích từ cuối bảng xếp hạng cho tới khi vừa chỗ còn lại.

    Giữ ít nhất `MIN_KEPT_RESULTS` đoạn miễn là còn nằm trong `hard_tokens` (được ăn vào phần dự
    phòng); vượt cả `hard_tokens` thì bỏ tiếp. Trả về `(view, chunk_id của các đoạn bị bỏ)`.
    """
    if tool_name not in _SEARCH_TOOLS or not isinstance(view, dict):
        return view, set()
    results = view.get("results")
    if not isinstance(results, list) or not results or measure(view) <= soft_tokens:
        return view, set()

    kept = list(results)
    dropped: set[str] = set()
    fitted = view
    while kept:
        size = measure(fitted)
        if size <= soft_tokens or (len(kept) <= MIN_KEPT_RESULTS and size <= hard_tokens):
            break
        item = kept.pop()
        if isinstance(item, dict) and item.get("chunk_id"):
            dropped.add(str(item["chunk_id"]))
        fitted = {
            **view,
            "results": list(kept),
            "message": (
                f"Đã lược bỏ {len(results) - len(kept)} đoạn trích xếp hạng thấp hơn vì "
                "context gần đầy."
            ),
        }
    return fitted, dropped
