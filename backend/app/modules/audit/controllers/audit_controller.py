"""UC-04 Audit Log — Controller (Admin Portal).

Endpoints (tất cả require_admin):
  GET /audit/external-queries          → AuditLogListOut    (thay response_model cũ)
  GET /audit/external-queries/summary  → AuditSummaryOut    (mới)
  GET /audit/external-queries/export   → StreamingResponse  (mới, CSV)
  GET /audit/external-queries/{record_id} → AuditLogDetailOut (mới)

[IMPORTANT] Thứ tự route: /summary và /export phải khai báo TRƯỚC /{record_id}
để FastAPI không nhầm path.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.infrastructure.database import get_session
from app.modules.audit.dtos.audit import (
    AuditLogDetailOut,
    AuditLogFilter,
    AuditLogListOut,
    AuditSummaryOut,
    FeedbackSummaryOut,
)
from app.modules.audit.services.audit_service import AuditService

router = APIRouter(prefix="/audit", tags=["audit"], dependencies=[Depends(require_admin)])


# ---------------------------------------------------------------------------
# GET /audit/external-queries   — danh sách + pagination (nâng cấp cũ)
# ---------------------------------------------------------------------------


@router.get("/external-queries", response_model=AuditLogListOut)
async def list_external_queries(
    f: AuditLogFilter = Depends(),
    session: AsyncSession = Depends(get_session),
) -> AuditLogListOut:
    """Danh sách nhật ký kiểm toán, có filter & phân trang.

    - Mặc định sort queried_at DESC, giới hạn 200 dòng/trang.
    - Không trả response_result để tránh payload lớn.
    """
    _validate_date_range(f.since, f.until)
    return await AuditService(session).list_logs(f)


# ---------------------------------------------------------------------------
# GET /audit/external-queries/summary  — phải trước /{record_id}
# ---------------------------------------------------------------------------


@router.get("/external-queries/summary", response_model=AuditSummaryOut)
async def get_external_queries_summary(
    f: AuditLogFilter = Depends(),
    session: AsyncSession = Depends(get_session),
) -> AuditSummaryOut:
    """Thống kê tổng hợp theo filter: by_system, by_actor, by_status."""
    _validate_date_range(f.since, f.until)
    return await AuditService(session).get_summary(f)


# ---------------------------------------------------------------------------
# GET /audit/external-queries/export  — phải trước /{record_id}
# ---------------------------------------------------------------------------


@router.get("/external-queries/export")
async def export_external_queries_csv(
    f: AuditLogFilter = Depends(),
    session: AsyncSession = Depends(get_session),
) -> StreamingResponse:
    """Xuất CSV nhật ký kiểm toán (không có cột response_result).

    - Giới hạn 10 000 dòng. Tên file: audit_export_<ISO date>.csv.
    - Streaming response — không giữ toàn bộ trong RAM.
    """
    _validate_date_range(f.since, f.until)
    if f.limit > 10_000:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Giới hạn export tối đa 10 000 dòng (limit <= 10000)",
        )
    # Cho phép limit lớn hơn khi export
    f.limit = min(f.limit, 10_000)

    today = datetime.now(UTC).date().isoformat()
    filename = f"audit_export_{today}.csv"

    svc = AuditService(session)

    return StreamingResponse(
        svc.export_csv(f),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------------------------------------------------------------------------
# GET /audit/external-queries/{record_id}  — phải sau /summary và /export
# ---------------------------------------------------------------------------


@router.get("/external-queries/{record_id}", response_model=AuditLogDetailOut)
async def get_external_query_detail(
    record_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> AuditLogDetailOut:
    """Chi tiết 1 bản ghi nhật ký — có response_result và run_turn."""
    return await AuditService(session).get_log_detail(record_id)


# ---------------------------------------------------------------------------
# GET /audit/feedback-summary — Thống kê đánh giá chất lượng AI (Admin Dashboard)
# ---------------------------------------------------------------------------


@router.get("/feedback-summary", response_model=FeedbackSummaryOut)
async def get_feedback_summary(
    session: AsyncSession = Depends(get_session),
) -> FeedbackSummaryOut:
    """Thống kê tỉ lệ Tốt/Chưa tốt, top mã lỗi phổ biến và danh sách đánh giá Chưa tốt gần nhất."""
    return await AuditService(session).get_feedback_summary()


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------


def _validate_date_range(since: datetime | None, until: datetime | None) -> None:
    if since and until and until < since:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="'until' phải >= 'since'",
        )
