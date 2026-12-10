"""DTO trang "Hiệu năng AI" (Admin): số đo theo lượt hỏi, thống kê lỗi, drill-down và phản hồi."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import Query
from pydantic import BaseModel

Origin = Literal["CHAT", "APPRAISAL", "ALL"]
Bucket = Literal["hour", "day"]

# Khoảng thời gian tối đa một lần truy vấn (giới hạn chi phí percentile)
MAX_RANGE_DAYS = 90
DEFAULT_RANGE_DAYS = 7


class PerformanceFilter:
    """Query params chung: khoảng thời gian, model, nguồn lượt (`CHAT` mặc định, `APPRAISAL`, `ALL`).

    `since`/`until` không có múi giờ được hiểu là UTC. Mặc định 7 ngày gần nhất.
    """

    def __init__(
        self,
        since: datetime | None = Query(None, description="Từ thời điểm (ISO 8601)"),
        until: datetime | None = Query(None, description="Đến thời điểm (ISO 8601)"),
        models: list[str] | None = Query(None, alias="models[]", description="Lọc theo tên model"),
        origin: Origin = Query("CHAT", description="Nguồn lượt: CHAT | APPRAISAL | ALL"),
    ):
        until = _aware(until) or datetime.now(UTC)
        since = _aware(since) or (until - timedelta(days=DEFAULT_RANGE_DAYS))
        self.since = since
        self.until = until
        self.models = [m for m in (models or []) if m] or None
        self.origin = origin

    @property
    def range_hours(self) -> float:
        return (self.until - self.since).total_seconds() / 3600.0


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


class PercentilesOut(BaseModel):
    """Percentile (ms) của một chỉ số. `count` = số lượt có mốc đó; None khi không có mẫu."""

    p50: float | None = None
    p95: float | None = None
    p99: float | None = None
    count: int = 0


class LatencyBreakdownOut(BaseModel):
    """Trung bình mỗi lượt (ms). `other_ms` = tổng - (thinking + sinh text + tool): intent gate, DB, mạng..."""

    thinking_ms: float = 0.0
    generating_ms: float = 0.0
    tool_ms: float = 0.0
    other_ms: float = 0.0


class PerformanceSummaryOut(BaseModel):
    turns: int
    since: datetime
    until: datetime
    ttft: PercentilesOut
    first_text: PercentilesOut
    last_text: PercentilesOut
    total: PercentilesOut
    avg_steps: float | None = None
    breakdown: LatencyBreakdownOut
    by_status: dict[str, int]
    success_rate: float | None = None  # %, COMPLETED + OUT_OF_SCOPE / tổng lượt đã kết thúc
    error_rate: float | None = None  # %, FAILED / tổng lượt đã kết thúc
    diagnosis: Literal["THINKING", "GENERATING", "TOOL", "OTHER"] | None = None


class TimeseriesPointOut(BaseModel):
    bucket_start: datetime
    turns: int
    failed: int
    ttft_p95: float | None = None
    first_text_p95: float | None = None
    last_text_p95: float | None = None
    total_p95: float | None = None
    thinking_ms: float = 0.0  # trung bình mỗi lượt trong bucket
    generating_ms: float = 0.0
    tool_ms: float = 0.0


class PerformanceTimeseriesOut(BaseModel):
    bucket: Bucket
    items: list[TimeseriesPointOut]


class ReasonCountOut(BaseModel):
    reason: str
    count: int


class ExternalSourceErrorOut(BaseModel):
    system_code: str
    calls: int
    failed: int
    timeout: int
    error_rate: float  # % (FAILED + TIMEOUT) / calls


class ErrorSeriesPointOut(BaseModel):
    bucket_start: datetime
    total: int
    by_reason: dict[str, int]


class PerformanceErrorsOut(BaseModel):
    by_status: dict[str, int]
    by_termination: list[ReasonCountOut]
    external_sources: list[ExternalSourceErrorOut]
    bucket: Bucket
    series: list[ErrorSeriesPointOut]


class TurnPerformanceItemOut(BaseModel):
    turn_id: uuid.UUID
    run_id: uuid.UUID | None
    created_at: datetime
    user_query: str
    origin: str
    model_name: str | None
    status: str
    termination_reason: str | None
    steps: int | None
    ttft_ms: int | None
    first_text_ms: int | None
    last_text_ms: int | None
    total_ms: int
    langfuse_url: str | None = None


class TurnPerformanceListOut(BaseModel):
    items: list[TurnPerformanceItemOut]
    total: int
    offset: int
    limit: int


class TurnFeedbackOut(BaseModel):
    rating: str
    reasons: list[str]
    comment: str | None = None
    username: str
    created_at: datetime


class TurnPerformanceDetailOut(TurnPerformanceItemOut):
    thinking_ms: int | None
    generating_ms: int | None
    tool_ms: int
    llm_calls: int
    tool_calls: int
    workspace_id: uuid.UUID | None = None
    feedbacks: list[TurnFeedbackOut] = []


# ---- Phản hồi (feedback) --------------------------------------------------


class FeedbackTrendPointOut(BaseModel):
    bucket_start: datetime
    good: int
    bad: int
    good_rate: float | None = None


class FeedbackTrendOut(BaseModel):
    bucket: Bucket
    items: list[FeedbackTrendPointOut]


class FeedbackListItemOut(BaseModel):
    feedback_id: uuid.UUID
    turn_id: uuid.UUID
    run_id: uuid.UUID | None
    username: str
    user_query: str
    rating: str
    reasons: list[str]
    comment: str | None = None
    created_at: datetime
    langfuse_url: str | None = None


class FeedbackListOut(BaseModel):
    items: list[FeedbackListItemOut]
    total: int
    offset: int
    limit: int
