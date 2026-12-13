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

# Đo trên trace eval: prompt hệ thống, câu hỏi, câu trả lời tiếng Việt khoảng 2,0–2,4 ký tự/token. Lấy 2 để ước lượng dư.
CHARS_PER_TOKEN = 2
# Kết quả tool (JSON) đo trên trace qwen3-14b khoảng 2,3–2,9 ký tự/token. Mặc định cho lượt đầu; sau đó tự đo lại.
TOOL_CHARS_PER_TOKEN = 2.5
# Biên cho tỷ lệ tự đo từ usage, tránh một lần đo lệch làm hỏng ước lượng
MIN_CHARS_PER_TOKEN = 2.0
MAX_CHARS_PER_TOKEN = 4.5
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


def estimate_tool_tokens(text: str, chars_per_token: float | None = None) -> int:
    """Token của một kết quả tool; `chars_per_token` là tỷ lệ đã tự đo trong run (nếu có)."""
    return int(len(text) / (chars_per_token or TOOL_CHARS_PER_TOKEN))


def _message_chars(message: dict[str, Any]) -> int:
    chars = len(str(message.get("content") or ""))
    if message.get("tool_calls"):
        chars += len(json.dumps(message["tool_calls"], ensure_ascii=False))
    return chars


def _messages_tokens(messages: Sequence[dict[str, Any]], tool_ratio: float | None) -> int:
    """Kết quả tool tính theo tỷ lệ của tool, phần còn lại theo `CHARS_PER_TOKEN`."""
    tool_chars = sum(_message_chars(m) for m in messages if m.get("role") == "tool")
    other_chars = sum(_message_chars(m) for m in messages if m.get("role") != "tool")
    return int(tool_chars / (tool_ratio or TOOL_CHARS_PER_TOKEN)) + other_chars // CHARS_PER_TOKEN


def calibrate_tool_ratio(state: AgentState, new_prompt_tokens: int, sent_messages: int) -> None:
    """Sau mỗi lần gọi LLM: đo lại số ký tự/token của kết quả tool từ chênh lệch `usage.prompt_tokens`.

    Chỉ đo khi phần message mới thêm chủ yếu là kết quả tool; phần không phải tool tính theo tỷ lệ mặc định.
    """
    if state.last_prompt_tokens <= 0 or sent_messages <= state.measured_messages:
        return
    added = state.messages[state.measured_messages : sent_messages]
    tool_chars = sum(_message_chars(m) for m in added if m.get("role") == "tool")
    if tool_chars < 2000:
        return
    other_tokens = sum(_message_chars(m) for m in added if m.get("role") != "tool") // CHARS_PER_TOKEN
    tool_tokens = new_prompt_tokens - state.last_prompt_tokens - other_tokens
    if tool_tokens <= 0:
        return
    ratio = tool_chars / tool_tokens
    state.tool_chars_per_token = min(MAX_CHARS_PER_TOKEN, max(MIN_CHARS_PER_TOKEN, ratio))


def estimate_context_tokens(state: AgentState, tool_specs: Sequence[dict[str, Any]]) -> int:
    """Ước lượng số token của request kế tiếp.

    Ưu tiên `usage.prompt_tokens` của lần gọi trước cộng phần message nối thêm sau đó; nếu nhà cung
    cấp không trả usage (hoặc run vừa nạp từ checkpoint) thì quy đổi toàn bộ từ số ký tự.
    """
    ratio = state.tool_chars_per_token
    if state.last_prompt_tokens > 0:
        new_messages = state.messages[state.measured_messages :]
        return state.last_prompt_tokens + _messages_tokens(new_messages, ratio)
    specs_chars = len(json.dumps(list(tool_specs), ensure_ascii=False))
    return _messages_tokens(state.messages, ratio) + specs_chars // CHARS_PER_TOKEN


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
