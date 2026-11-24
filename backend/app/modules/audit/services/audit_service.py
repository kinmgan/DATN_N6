"""UC-04: AuditService — điều phối + map Row → DTO cho Admin Portal.

Chỉ đọc (READ-ONLY). Mọi ghi nhật ký đi qua ExternalQueryService.record_query().
"""

from __future__ import annotations

import csv
import io
import uuid
from collections.abc import AsyncGenerator
from datetime import date
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.modules.audit.dtos.audit import (
    AuditLogDetailOut,
    AuditLogFilter,
    AuditLogItemOut,
    AuditLogListOut,
    AuditSummaryOut,
    AuditUserRef,
    AuditWorkspaceRef,
    FeedbackReasonStatOut,
    FeedbackSummaryOut,
    RecentBadFeedbackOut,
)
from app.modules.audit.repositories.feedback_audit_repository import FeedbackAuditRepository
from app.modules.external_query.services.external_query_service import ExternalQueryService


def _row_to_item(row: Any) -> AuditLogItemOut:
    """Map 1 Row enriched → AuditLogItemOut."""
    actor_type = "USER" if row.user_id is not None else "AGENT"
    user_ref = (
        AuditUserRef(user_id=row.user_id, username=row.username)
        if row.user_id is not None
        else None
    )
    workspace_ref = AuditWorkspaceRef(
        workspace_id=row.workspace_id,
        application_id=row.application_id,
        company_name=row.company_name,
        tax_code=row.tax_code,
    )
    return AuditLogItemOut(
        record_id=row.record_id,
        queried_at=row.queried_at,
        system_code=row.system_code,
        system_name=row.system_name,
        actor_type=actor_type,
        user=user_ref,
        run_id=row.run_id,
        workspace=workspace_ref,
        lookup_key=row.lookup_key,
        start_date=row.start_date.isoformat() if isinstance(row.start_date, date) else row.start_date,
        end_date=row.end_date.isoformat() if isinstance(row.end_date, date) else row.end_date,
        response_status=row.response_status,
    )


def _row_to_detail(row: Any) -> AuditLogDetailOut:
    """Map 1 Row enriched (get_detail) → AuditLogDetailOut."""
    item = _row_to_item(row)
    return AuditLogDetailOut(
        **item.model_dump(),
        response_result=row.response_result,
        run_turn=row.run_turn,
    )


class AuditService:
    """UC-04: xem nhật ký truy cập nguồn ngoài của người dùng và AI Agent.

    Nhật ký chính là `external_query_records` (append-only, trigger DB chặn UPDATE/DELETE).
    Module audit đi qua ExternalQueryService, không đụng repository/model của module khác.
    """

    def __init__(self, session: AsyncSession):
        self._eq = ExternalQueryService(session)
        self._fb_repo = FeedbackAuditRepository(session)

    async def get_feedback_summary(self, *, recent_limit: int = 5) -> FeedbackSummaryOut:
        """Thống kê đánh giá chất lượng phản hồi AI từ chuyên viên."""
        rating_counts = await self._fb_repo.count_by_rating()
        good_count = rating_counts.get("GOOD", 0)
        bad_count = rating_counts.get("BAD", 0)
        total = good_count + bad_count
        good_rate = round((good_count / total) * 100, 1) if total > 0 else 0.0

        reason_rows = await self._fb_repo.count_by_reason()
        top_reasons = [FeedbackReasonStatOut(reason=code, count=cnt) for code, cnt in reason_rows]

        recent_rows = await self._fb_repo.list_recent_bad(limit=recent_limit)
        recent_bad = [
            RecentBadFeedbackOut(
                feedback_id=row.feedback_id,
                username=row.username,
                user_query=row.user_query,
                reasons=[r.value if hasattr(r, "value") else str(r) for r in (row.reasons or [])],
                comment=row.comment,
                created_at=row.created_at,
            )
            for row in recent_rows
        ]

        return FeedbackSummaryOut(
            total=total,
            good_count=good_count,
            bad_count=bad_count,
            good_rate=good_rate,
            top_reasons=top_reasons,
            recent_bad=recent_bad,
        )

    async def list_external_access_logs(self, **filters: Any) -> list[Any]:
        """Backward-compat cho controller cũ (chưa migrate sang list_logs)."""
        return await self._eq.list_records(**filters)

    async def list_logs(self, f: AuditLogFilter) -> AuditLogListOut:
        """Danh sách nhật ký enriched với pagination."""
        rows, total = await _gather_list_and_count(self._eq, f)
        items = [_row_to_item(r) for r in rows]
        return AuditLogListOut(items=items, total=total, offset=f.offset, limit=f.limit)

    async def get_summary(self, f: AuditLogFilter) -> AuditSummaryOut:
        """Thống kê tổng hợp theo filter hiện tại."""
        data = await self._eq.summary_records_enriched(f)
        return AuditSummaryOut(
            total=data["total"],
            by_system=data["by_system"],
            by_actor=data["by_actor"],
            by_status=data["by_status"],
        )

    async def get_log_detail(self, record_id: uuid.UUID) -> AuditLogDetailOut:
        """Chi tiết 1 bản ghi — có response_result và run_turn."""
        row = await self._eq.get_record_detail_admin(record_id)
        if row is None:
            raise NotFoundError("Không tìm thấy bản ghi nhật ký kiểm toán", details={"record_id": str(record_id)})
        return _row_to_detail(row)

    async def export_csv(self, f: AuditLogFilter) -> AsyncGenerator[str, None]:
        """Stream CSV (không có cột response_result).

        Caller chịu trách nhiệm set StreamingResponse với media_type="text/csv".
        """
        # Export cho phép limit lớn hơn (tối đa 10 000 dòng, kiểm tra ở controller)
        rows = await self._eq.list_records_enriched(f)

        output = io.StringIO()
        writer = csv.writer(output)

        # Header
        writer.writerow([
            "record_id", "queried_at", "system_code", "system_name",
            "actor_type", "user_id", "username", "run_id",
            "workspace_id", "application_id", "company_name", "tax_code",
            "lookup_key", "start_date", "end_date", "response_status",
        ])
        yield output.getvalue()
        output.seek(0)
        output.truncate(0)

        for row in rows:
            actor_type = "USER" if row.user_id is not None else "AGENT"
            writer.writerow([
                str(row.record_id),
                row.queried_at.isoformat(),
                row.system_code,
                row.system_name,
                actor_type,
                str(row.user_id) if row.user_id else "",
                row.username or "",
                str(row.run_id) if row.run_id else "",
                str(row.workspace_id),
                str(row.application_id),
                row.company_name,
                row.tax_code,
                row.lookup_key,
                row.start_date.isoformat() if isinstance(row.start_date, date) else (row.start_date or ""),
                row.end_date.isoformat() if isinstance(row.end_date, date) else (row.end_date or ""),
                row.response_status or "",
            ])
            yield output.getvalue()
            output.seek(0)
            output.truncate(0)


async def _gather_list_and_count(
    eq: ExternalQueryService, f: AuditLogFilter
) -> tuple[list[Any], int]:
    """Chạy list + count song song bằng asyncio.gather."""
    import asyncio  # noqa: PLC0415

    rows, total = await asyncio.gather(
        eq.list_records_enriched(f),
        eq.count_records_enriched(f),
    )
    return rows, total
