"""UC-04 Audit Log — Controller (Admin Portal).

Endpoints (tất cả require_admin):
  GET /audit/external-queries          → AuditLogListOut    (thay response_model cũ)
  GET /audit/external-queries/summary  → AuditSummaryOut    (mới)
  GET /audit/external-queries/export   → xlsx (mặc định) | csv
  GET /audit/external-queries/{record_id} → AuditLogDetailOut (mới)

[IMPORTANT] Thứ tự route: /summary và /export phải khai báo TRƯỚC /{record_id}
để FastAPI không nhầm path.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.infrastructure.database import get_session
from app.modules.audit.dtos.audit import (
    AuditLogDetailOut,
    AuditLogFilter,
    AuditLogListOut,
    AuditSummaryOut,
    FeedbackSummaryOut,
    KbAuditFilter,
    KbAuditSummaryOut,
    KbAuditVersionDetailOut,
    KbAuditVersionListOut,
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
async def export_external_queries(
    f: AuditLogFilter = Depends(),
    fmt: Literal["xlsx", "csv"] = Query("xlsx", alias="format"),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Xuất nhật ký kiểm toán (Excel mặc định, hoặc CSV) theo filter + khoảng thời gian.

    - Không có cột response_result. Tối đa 10 000 dòng (bỏ qua limit/offset phân trang).
    - Tên file: audit_export_<ISO date>.<xlsx|csv>.
    """
    _validate_date_range(f.since, f.until)
    f.offset = 0
    f.limit = 10_000

    today = datetime.now(UTC).date().isoformat()
    filename = f"audit_export_{today}.{fmt}"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    svc = AuditService(session)

    if fmt == "csv":
        return StreamingResponse(
            svc.export_csv(f),
            media_type="text/csv; charset=utf-8",
            headers=headers,
        )
    return Response(
        content=await svc.export_xlsx(f),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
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
    since: datetime | None = Query(None, description="Từ thời điểm (ISO 8601); bỏ trống = toàn bộ thời gian"),
    until: datetime | None = Query(None, description="Đến thời điểm (ISO 8601)"),
    session: AsyncSession = Depends(get_session),
) -> FeedbackSummaryOut:
    """Thống kê tỉ lệ Tốt/Chưa tốt, top mã lỗi phổ biến và danh sách đánh giá Chưa tốt gần nhất."""
    return await AuditService(session).get_feedback_summary(
        since=_as_utc(since), until=_as_utc(until)
    )


# ---------------------------------------------------------------------------
# Knowledge Base Version Audit — /audit/knowledge-versions* (read-only, 0 migration)
# ---------------------------------------------------------------------------


@router.get("/knowledge-versions", response_model=KbAuditVersionListOut)
async def list_kb_audit_versions(
    f: KbAuditFilter = Depends(),
    session: AsyncSession = Depends(get_session),
) -> KbAuditVersionListOut:
    """Lịch sử phiên bản Kho tri thức (KB) kèm trạng thái hiệu lực và số lượt Agent trích dẫn."""
    _validate_date_range(f.since, f.until)
    return await AuditService(session).list_kb_versions(f)


@router.get("/knowledge-versions/summary", response_model=KbAuditSummaryOut)
async def get_kb_audit_summary(
    f: KbAuditFilter = Depends(),
    session: AsyncSession = Depends(get_session),
) -> KbAuditSummaryOut:
    """Thống kê tổng hợp phiên bản KB theo trạng thái hiệu lực, trạng thái xử lý và lượt trích dẫn."""
    _validate_date_range(f.since, f.until)
    return await AuditService(session).get_kb_summary(f)


@router.get("/knowledge-versions/export")
async def export_kb_audit_versions(
    f: KbAuditFilter = Depends(),
    fmt: Literal["xlsx", "csv"] = Query("xlsx", alias="format"),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Xuất nhật ký kiểm toán phiên bản Kho tri thức (Excel mặc định hoặc CSV)."""
    _validate_date_range(f.since, f.until)
    f.offset = 0
    f.limit = 10_000

    today = datetime.now(UTC).date().isoformat()
    filename = f"kb_audit_export_{today}.{fmt}"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    svc = AuditService(session)

    if fmt == "csv":
        return StreamingResponse(
            svc.export_kb_csv(f),
            media_type="text/csv; charset=utf-8",
            headers=headers,
        )
    return Response(
        content=await svc.export_kb_xlsx(f),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )


@router.get("/knowledge-versions/{version_id}", response_model=KbAuditVersionDetailOut)
async def get_kb_audit_version_detail(
    version_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> KbAuditVersionDetailOut:
    """Chi tiết 1 phiên bản KB kèm danh sách các lượt AI Agent đã trích dẫn."""
    return await AuditService(session).get_kb_version_detail(version_id)


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------


def _as_utc(value: datetime | None) -> datetime | None:
    return value if value is None or value.tzinfo is not None else value.replace(tzinfo=UTC)


def _validate_date_range(since: datetime | None, until: datetime | None) -> None:
    if since and until and until < since:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="'until' phải >= 'since'",
        )
