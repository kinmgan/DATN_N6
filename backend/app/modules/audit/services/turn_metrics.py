"""Tính số đo hiệu năng của một lượt hỏi từ các mốc thời gian của từng lần gọi LLM (hàm thuần, không I/O).

Định nghĩa (đơn vị mili-giây, gốc `t0` = lúc nhận yêu cầu):
- `ttft_ms`: delta đầu tiên bất kỳ loại nào của bất kỳ lần gọi nào.
- `first_text_ms` / `last_text_ms`: chữ đầu / cuối của lần gọi CUỐI CÙNG có sinh chữ (câu trả lời).
- `thinking_ms`: tổng (chữ đầu - bắt đầu gọi) mọi lần gọi; lần gọi không có chữ (chỉ gọi tool) tính cả thời gian gọi.
- `generating_ms`: tổng (chữ cuối - chữ đầu) mọi lần gọi có chữ.
- `total_ms`: từ `t0` đến lúc lượt kết thúc.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass

from app.infrastructure.llm_gateway.types import CallTiming

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class TurnMetricsValues:
    total_ms: int
    ttft_ms: int | None = None
    first_text_ms: int | None = None
    last_text_ms: int | None = None
    thinking_ms: int | None = None
    generating_ms: int | None = None
    tool_ms: int = 0
    llm_calls: int = 0
    tool_calls: int = 0


def _ms(seconds: float) -> int:
    return max(0, round(seconds * 1000.0))


def compute_turn_metrics(
    *,
    t0: float,
    t_end: float,
    timings: Sequence[CallTiming],
    tool_ms: float = 0.0,
    tool_calls: int = 0,
) -> TurnMetricsValues:
    """`t0`, `t_end`, mốc trong `timings` cùng hệ `time.perf_counter()` (giây); `tool_ms` là mili-giây."""
    total_ms = _ms(t_end - t0)
    values = TurnMetricsValues(
        total_ms=total_ms,
        tool_ms=max(0, round(tool_ms)),
        llm_calls=len(timings),
        tool_calls=max(0, tool_calls),
    )
    if not timings:
        return values

    first_tokens = [
        t.first_token if t.first_token is not None else t.first_text
        for t in timings
        if (t.first_token if t.first_token is not None else t.first_text) is not None
    ]
    if first_tokens:
        values.ttft_ms = _ms(min(first_tokens) - t0)

    thinking = 0.0
    generating = 0.0
    measured = False
    for t in timings:
        if t.first_text is not None:
            thinking += t.first_text - t.started
            if t.last_text is not None:
                generating += t.last_text - t.first_text
            measured = True
        elif t.ended is not None:
            thinking += t.ended - t.started
            measured = True
    if measured:
        values.thinking_ms = _ms(thinking)
        values.generating_ms = _ms(generating)

    final = next((t for t in reversed(timings) if t.first_text is not None), None)
    if final is not None:
        values.first_text_ms = _ms(final.first_text - t0)  # type: ignore[operator]
        values.last_text_ms = _ms((final.last_text or final.first_text) - t0)  # type: ignore[operator]
        # Giữ đơn điệu ttft <= first_text <= last_text <= total dù sai số làm tròn / đồng hồ
        if values.ttft_ms is not None:
            values.ttft_ms = min(values.ttft_ms, values.first_text_ms)
        values.total_ms = max(values.total_ms, values.last_text_ms)
    return values


