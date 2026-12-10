"""PerformanceService - trang "Hiệu năng AI" của Admin (chỉ đọc): ghép số liệu từ repository thành DTO."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import RatingEnum
from app.core.exceptions import BadRequestError, NotFoundError
from app.modules.audit.dtos.performance import (
    MAX_RANGE_DAYS,
    Bucket,
    ErrorSeriesPointOut,
    ExternalSourceErrorOut,
    FeedbackListItemOut,
    FeedbackListOut,
    FeedbackTrendOut,
    FeedbackTrendPointOut,
    LatencyBreakdownOut,
    PercentilesOut,
    PerformanceErrorsOut,
    PerformanceFilter,
    PerformanceSummaryOut,
    PerformanceTimeseriesOut,
    ReasonCountOut,
    TimeseriesPointOut,
    TurnFeedbackOut,
    TurnPerformanceDetailOut,
    TurnPerformanceItemOut,
    TurnPerformanceListOut,
)
from app.modules.audit.repositories.feedback_audit_repository import FeedbackAuditRepository
from app.modules.audit.repositories.performance_repository import (
    PerformanceRepository,
    SortField,
    TurnFilter,
)


def langfuse_trace_url(turn_id: uuid.UUID) -> str | None:
    """Link mở trace của lượt trong Langfuse (`trace_id = turn_id`); None khi tắt hoặc chưa cấu hình URL."""
    s = get_settings()
    base = (s.langfuse_public_url or "").strip().rstrip("/")
    if not s.langfuse_enabled or not base:
        return None
    return f"{base}/trace/{turn_id}"


def validate_range(f: PerformanceFilter) -> None:
    if f.since >= f.until:
        raise BadRequestError("`since` phải nhỏ hơn `until`")
    if (f.until - f.since).days > MAX_RANGE_DAYS:
        raise BadRequestError(f"Khoảng thời gian tối đa {MAX_RANGE_DAYS} ngày")


def pick_bucket(f: PerformanceFilter, bucket: Bucket | None) -> Bucket:
    """Mặc định theo giờ khi khoảng ≤ 48 giờ, ngược lại theo ngày."""
    return bucket or ("hour" if f.range_hours <= 48 else "day")


def _as_utc(value: datetime) -> datetime:
    """Mốc bucket từ `date_trunc(... AT TIME ZONE 'UTC')` là naive UTC -> gắn múi giờ UTC."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _percentiles(values: Any, count: int) -> PercentilesOut:
    if not values or count == 0:
        return PercentilesOut(count=count)
    p50, p95, p99 = (None if v is None else round(float(v), 1) for v in values)
    return PercentilesOut(p50=p50, p95=p95, p99=p99, count=count)


def _num(value: Any) -> float | None:
    return None if value is None else round(float(value), 1)


def _enum_text(value: Any) -> str | None:
    if value is None:
        return None
    return value.value if hasattr(value, "value") else str(value)


class PerformanceService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = PerformanceRepository(session)
        self._fb = FeedbackAuditRepository(session)

    # ---- tổng quan ----------------------------------------------------------

    async def get_summary(self, f: PerformanceFilter) -> PerformanceSummaryOut:
        validate_range(f)
        data = await self._repo.summary(f)
        row, by_status = data["row"], data["by_status"]

        finished = sum(n for st, n in by_status.items() if st not in ("RECEIVED", "PROCESSING"))
        ok = by_status.get("COMPLETED", 0) + by_status.get("OUT_OF_SCOPE", 0)
        success_rate = round(ok / finished * 100, 1) if finished else None
        error_rate = round(by_status.get("FAILED", 0) / finished * 100, 1) if finished else None

        thinking = float(row.avg_thinking or 0.0)
        generating = float(row.avg_generating or 0.0)
        tool = float(row.avg_tool or 0.0)
        measured = row.avg_thinking is not None
        other = max(0.0, float(row.avg_total_measured or 0.0) - thinking - generating - tool) if measured else 0.0
        diagnosis = None
        if measured:
            parts = {"THINKING": thinking, "GENERATING": generating, "TOOL": tool, "OTHER": other}
            diagnosis = max(parts, key=parts.get)  # type: ignore[arg-type]

        return PerformanceSummaryOut(
            turns=int(row.turns),
            since=f.since,
            until=f.until,
            ttft=_percentiles(row.ttft, int(row.n_ttft)),
            first_text=_percentiles(row.first_text, int(row.n_first)),
            last_text=_percentiles(row.last_text, int(row.n_last)),
            total=_percentiles(row.total, int(row.turns)),
            avg_steps=_num(row.avg_steps),
            breakdown=LatencyBreakdownOut(
                thinking_ms=round(thinking, 1),
                generating_ms=round(generating, 1),
                tool_ms=round(tool, 1),
                other_ms=round(other, 1),
            ),
            by_status=by_status,
            success_rate=success_rate,
            error_rate=error_rate,
            diagnosis=diagnosis,  # type: ignore[arg-type]
        )

    async def get_timeseries(self, f: PerformanceFilter, bucket: Bucket | None) -> PerformanceTimeseriesOut:
        validate_range(f)
        chosen = pick_bucket(f, bucket)
        rows = await self._repo.timeseries(f, chosen)
        return PerformanceTimeseriesOut(
            bucket=chosen,
            items=[
                TimeseriesPointOut(
                    bucket_start=_as_utc(r.bucket_start),
                    turns=int(r.turns),
                    failed=int(r.failed),
                    ttft_p95=_num(r.ttft_p95),
                    first_text_p95=_num(r.first_text_p95),
                    last_text_p95=_num(r.last_text_p95),
                    total_p95=_num(r.total_p95),
                    thinking_ms=_num(r.thinking) or 0.0,
                    generating_ms=_num(r.generating) or 0.0,
                    tool_ms=_num(r.tool) or 0.0,
                )
                for r in rows
            ],
        )

    # ---- lỗi ----------------------------------------------------------------

    async def get_errors(self, f: PerformanceFilter, bucket: Bucket | None) -> PerformanceErrorsOut:
        validate_range(f)
        chosen = pick_bucket(f, bucket)
        summary = await self._repo.summary(f)
        termination = await self._repo.termination_counts(f)
        series_rows = await self._repo.error_series(f, chosen)
        sources = await self._repo.external_source_errors(f)

        series: dict[datetime, dict[str, int]] = {}
        for bucket_start, reason, n in series_rows:
            series.setdefault(_as_utc(bucket_start), {})[reason] = n

        return PerformanceErrorsOut(
            by_status=summary["by_status"],
            by_termination=[ReasonCountOut(reason=r, count=n) for r, n in termination],
            external_sources=[
                ExternalSourceErrorOut(
                    system_code=r.system_code,
                    calls=int(r.calls),
                    failed=int(r.failed),
                    timeout=int(r.timeout),
                    error_rate=round((int(r.failed) + int(r.timeout)) / int(r.calls) * 100, 1) if r.calls else 0.0,
                )
                for r in sources
            ],
            bucket=chosen,
            series=[
                ErrorSeriesPointOut(bucket_start=b, total=sum(v.values()), by_reason=v)
                for b, v in sorted(series.items())
            ],
        )

    # ---- drill-down ---------------------------------------------------------

    @staticmethod
    def _turn_item(row: Any) -> dict[str, Any]:
        tm = row.TurnMetrics
        return {
            "turn_id": tm.turn_id,
            "run_id": tm.run_id,
            "created_at": tm.created_at,
            "user_query": (row.user_query or "")[:300],
            "origin": tm.origin,
            "model_name": tm.model_name,
            "status": _enum_text(row.turn_status) or "",
            "termination_reason": _enum_text(row.termination_reason),
            "steps": row.iteration_steps,
            "ttft_ms": tm.ttft_ms,
            "first_text_ms": tm.first_text_ms,
            "last_text_ms": tm.last_text_ms,
            "total_ms": tm.total_ms,
            "langfuse_url": langfuse_trace_url(tm.turn_id),
        }

    async def list_turns(
        self,
        f: PerformanceFilter,
        *,
        turn_filter: TurnFilter,
        sort: SortField,
        offset: int,
        limit: int,
    ) -> TurnPerformanceListOut:
        validate_range(f)
        rows, total = await self._repo.list_turns(
            f, turn_filter=turn_filter, sort=sort, offset=offset, limit=limit
        )
        return TurnPerformanceListOut(
            items=[TurnPerformanceItemOut(**self._turn_item(r)) for r in rows],
            total=total,
            offset=offset,
            limit=limit,
        )

    async def get_turn(self, turn_id: uuid.UUID) -> TurnPerformanceDetailOut:
        row = await self._repo.get_turn(turn_id)
        if row is None:
            raise NotFoundError("Không có số đo hiệu năng cho lượt này", details={"turn_id": str(turn_id)})
        tm = row.TurnMetrics
        item = self._turn_item(row)
        item["user_query"] = row.user_query or ""  # chi tiết: đầy đủ, không cắt
        feedbacks = await self._repo.feedbacks_of_turn(turn_id)
        return TurnPerformanceDetailOut(
            **item,
            thinking_ms=tm.thinking_ms,
            generating_ms=tm.generating_ms,
            tool_ms=tm.tool_ms,
            llm_calls=tm.llm_calls,
            tool_calls=tm.tool_calls,
            workspace_id=row.workspace_id,
            feedbacks=[
                TurnFeedbackOut(
                    rating=_enum_text(fb.rating) or "",
                    reasons=[_enum_text(r) or "" for r in (fb.reasons or [])],
                    comment=fb.comment,
                    username=fb.username,
                    created_at=fb.created_at,
                )
                for fb in feedbacks
            ],
        )

    async def list_models(self, f: PerformanceFilter) -> list[str]:
        return await self._repo.distinct_models(f)

    # ---- phản hồi -----------------------------------------------------------

    async def get_feedback_trend(self, f: PerformanceFilter, bucket: Bucket | None) -> FeedbackTrendOut:
        validate_range(f)
        chosen = pick_bucket(f, bucket)
        rows = await self._fb.trend(f.since, f.until, chosen)
        return FeedbackTrendOut(
            bucket=chosen,
            items=[
                FeedbackTrendPointOut(
                    bucket_start=_as_utc(r.bucket_start),
                    good=int(r.good),
                    bad=int(r.bad),
                    good_rate=round(int(r.good) / (int(r.good) + int(r.bad)) * 100, 1)
                    if (int(r.good) + int(r.bad))
                    else None,
                )
                for r in rows
            ],
        )

    async def list_feedback(
        self,
        f: PerformanceFilter,
        *,
        rating: RatingEnum | None,
        offset: int,
        limit: int,
    ) -> FeedbackListOut:
        validate_range(f)
        rows, total = await self._fb.list_paged(
            rating=rating, since=f.since, until=f.until, offset=offset, limit=limit
        )
        return FeedbackListOut(
            items=[
                FeedbackListItemOut(
                    feedback_id=r.feedback_id,
                    turn_id=r.turn_id,
                    run_id=r.investigation_run_id,
                    username=r.username,
                    user_query=(r.user_query or "")[:300],
                    rating=_enum_text(r.rating) or "",
                    reasons=[_enum_text(x) or "" for x in (r.reasons or [])],
                    comment=r.comment,
                    created_at=r.created_at,
                    langfuse_url=langfuse_trace_url(r.turn_id),
                )
                for r in rows
            ],
            total=total,
            offset=offset,
            limit=limit,
        )
