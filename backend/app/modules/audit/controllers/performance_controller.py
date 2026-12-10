"""Trang "Hiệu năng AI" — Controller (Admin Portal, tất cả require_admin).

  GET /audit/performance/summary           → p50/p95/p99 của TTFT, first text, last text, tổng thời gian + tỷ lệ lỗi
  GET /audit/performance/timeseries        → chuỗi thời gian (p95 ba mốc, phân rã thinking/sinh text/tool)
  GET /audit/performance/errors            → lý do dừng, nguồn ngoài, chuỗi lỗi
  GET /audit/performance/models            → các model có số đo (cho bộ lọc)
  GET /audit/performance/turns             → danh sách lượt chậm / lỗi
  GET /audit/performance/turns/{turn_id}   → chi tiết một lượt (kèm feedback)
  GET /audit/feedback-trend, /audit/feedback-list → phản hồi của chuyên viên theo thời gian
"""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.core.enums import RatingEnum
from app.infrastructure.database import get_session
from app.modules.audit.dtos.performance import (
    Bucket,
    FeedbackListOut,
    FeedbackTrendOut,
    PerformanceErrorsOut,
    PerformanceFilter,
    PerformanceSummaryOut,
    PerformanceTimeseriesOut,
    TurnPerformanceDetailOut,
    TurnPerformanceListOut,
)
from app.modules.audit.repositories.performance_repository import SortField, TurnFilter
from app.modules.audit.services.performance_service import PerformanceService

router = APIRouter(prefix="/audit", tags=["audit-performance"], dependencies=[Depends(require_admin)])


@router.get("/performance/summary", response_model=PerformanceSummaryOut)
async def performance_summary(
    f: PerformanceFilter = Depends(), session: AsyncSession = Depends(get_session)
) -> PerformanceSummaryOut:
    return await PerformanceService(session).get_summary(f)


@router.get("/performance/timeseries", response_model=PerformanceTimeseriesOut)
async def performance_timeseries(
    f: PerformanceFilter = Depends(),
    bucket: Bucket | None = Query(None, description="Mặc định: giờ nếu khoảng ≤ 48h, ngược lại ngày"),
    session: AsyncSession = Depends(get_session),
) -> PerformanceTimeseriesOut:
    return await PerformanceService(session).get_timeseries(f, bucket)


@router.get("/performance/errors", response_model=PerformanceErrorsOut)
async def performance_errors(
    f: PerformanceFilter = Depends(),
    bucket: Bucket | None = Query(None),
    session: AsyncSession = Depends(get_session),
) -> PerformanceErrorsOut:
    return await PerformanceService(session).get_errors(f, bucket)


@router.get("/performance/models", response_model=list[str])
async def performance_models(
    f: PerformanceFilter = Depends(), session: AsyncSession = Depends(get_session)
) -> list[str]:
    return await PerformanceService(session).list_models(f)


@router.get("/performance/turns", response_model=TurnPerformanceListOut)
async def performance_turns(
    f: PerformanceFilter = Depends(),
    filter: TurnFilter = Query("slowest", description="slowest | errors | all"),
    sort: SortField = Query("total_ms"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
) -> TurnPerformanceListOut:
    return await PerformanceService(session).list_turns(
        f, turn_filter=filter, sort=sort, offset=offset, limit=limit
    )


@router.get("/performance/turns/{turn_id}", response_model=TurnPerformanceDetailOut)
async def performance_turn_detail(
    turn_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> TurnPerformanceDetailOut:
    return await PerformanceService(session).get_turn(turn_id)


@router.get("/feedback-trend", response_model=FeedbackTrendOut)
async def feedback_trend(
    f: PerformanceFilter = Depends(),
    bucket: Bucket | None = Query(None),
    session: AsyncSession = Depends(get_session),
) -> FeedbackTrendOut:
    return await PerformanceService(session).get_feedback_trend(f, bucket)


@router.get("/feedback-list", response_model=FeedbackListOut)
async def feedback_list(
    f: PerformanceFilter = Depends(),
    rating: Literal["GOOD", "BAD"] | None = Query("BAD"),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
) -> FeedbackListOut:
    return await PerformanceService(session).list_feedback(
        f, rating=RatingEnum(rating) if rating else None, offset=offset, limit=limit
    )
