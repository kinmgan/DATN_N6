"""compute_turn_metrics: mốc TTFT / first text / last text / thinking / sinh text từ CallTiming."""

from __future__ import annotations

from app.infrastructure.llm_gateway.types import CallTiming
from app.modules.audit.services.turn_metrics import compute_turn_metrics


def test_single_call_thinking_then_text():
    # Gọi lúc 0.5s; token đầu (reasoning) 2.5s; chữ đầu 10s; chữ cuối 12s; lượt kết thúc 12.5s
    t = CallTiming(started=100.5, first_token=102.5, first_text=110.0, last_text=112.0, ended=112.0)
    v = compute_turn_metrics(t0=100.0, t_end=112.5, timings=[t])
    assert v.ttft_ms == 2500
    assert v.first_text_ms == 10000
    assert v.last_text_ms == 12000
    assert v.total_ms == 12500
    assert v.thinking_ms == 9500  # 110.0 - 100.5
    assert v.generating_ms == 2000
    assert v.llm_calls == 1 and v.tool_ms == 0


def test_agent_with_tool_rounds_uses_last_text_call_for_final_marks():
    tool_round = CallTiming(started=1.0, first_token=1.5, first_text=None, last_text=None, ended=3.0)
    final = CallTiming(started=5.0, first_token=5.4, first_text=6.0, last_text=8.0, ended=8.0)
    v = compute_turn_metrics(t0=0.0, t_end=8.2, timings=[tool_round, final], tool_ms=2000, tool_calls=1)
    assert v.ttft_ms == 1500  # delta đầu tiên của mọi lần gọi
    assert v.first_text_ms == 6000 and v.last_text_ms == 8000
    assert v.thinking_ms == 2000 + 1000  # lần gọi tool (cả thời gian) + lần cuối đến chữ đầu
    assert v.generating_ms == 2000
    assert v.tool_ms == 2000 and v.tool_calls == 1 and v.llm_calls == 2


def test_no_reasoning_falls_back_to_first_text_for_ttft():
    t = CallTiming(started=0.0, first_token=None, first_text=1.0, last_text=2.0, ended=2.0)
    v = compute_turn_metrics(t0=0.0, t_end=2.0, timings=[t])
    assert v.ttft_ms == 1000 and v.first_text_ms == 1000


def test_no_timings_only_total():
    v = compute_turn_metrics(t0=0.0, t_end=1.234, timings=[])
    assert v.total_ms == 1234
    assert v.ttft_ms is None and v.first_text_ms is None and v.last_text_ms is None
    assert v.thinking_ms is None and v.generating_ms is None
    assert v.llm_calls == 0


def test_failed_before_any_text_keeps_marks_none():
    t = CallTiming(started=0.0, first_token=0.8, first_text=None, last_text=None, ended=None)
    v = compute_turn_metrics(t0=0.0, t_end=3.0, timings=[t])
    assert v.ttft_ms == 800
    assert v.first_text_ms is None and v.last_text_ms is None
    assert v.thinking_ms is None  # chưa kết thúc, không biết


def test_marks_are_monotonic():
    t = CallTiming(started=0.0, first_token=5.0, first_text=4.9999, last_text=4.9999, ended=5.0)
    v = compute_turn_metrics(t0=0.0, t_end=4.9, timings=[t])  # t_end nhỏ hơn mốc do sai số
    assert v.ttft_ms <= v.first_text_ms <= v.last_text_ms <= v.total_ms
