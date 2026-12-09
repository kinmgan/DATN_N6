from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

Role = Literal["system", "user", "assistant", "tool"]


@dataclass(slots=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(slots=True)
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0


@dataclass(slots=True)
class CallTiming:
    """Mốc thời gian (`time.perf_counter()`, giây) của MỘT lần gọi LLM ở chế độ stream.

    Người gọi truyền `timing_sink=<list>` vào `chat()`/`stream()`: gateway thêm đối tượng này vào list NGAY khi
    bắt đầu gọi rồi cập nhật dần, nên lần gọi bị lỗi/hủy giữa chừng vẫn để lại mốc đã đo được.

    - `first_token`: delta đầu tiên bất kỳ loại nào (reasoning, content hoặc tool_call).
    - `first_text` / `last_text`: delta content đầu / cuối (None nếu lần gọi không sinh chữ, vd chỉ gọi tool).
    - `ended`: lúc stream kết thúc.
    """

    started: float
    first_token: float | None = None
    first_text: float | None = None
    last_text: float | None = None
    ended: float | None = None


@dataclass(slots=True)
class ChatResult:
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    finish_reason: str | None = None
    usage: Usage = field(default_factory=Usage)
    model: str | None = None
    logprobs: dict[str, Any] | None = None


@dataclass(slots=True)
class ChatChunk:
    """Một mảnh khi stream (SSE)."""

    delta: str = ""
    finish_reason: str | None = None
    kind: Literal["content", "reasoning"] = "content"  # delta suy luận (thinking) tách khỏi chữ trả lời
