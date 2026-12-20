"""UC-04: AuditService — điều phối + map Row → DTO cho Admin Portal.

Chỉ đọc (READ-ONLY). Mọi ghi nhật ký đi qua ExternalQueryService.record_query().
"""

from __future__ import annotations

import csv
import io
import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, date, datetime, timedelta, timezone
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
    KbAuditCitationOut,
    KbAuditFilter,
    KbAuditSummaryOut,
    KbAuditVersionDetailOut,
    KbAuditVersionItemOut,
    KbAuditVersionListOut,
    RecentBadFeedbackOut,
)
from app.modules.audit.repositories.feedback_audit_repository import FeedbackAuditRepository
from app.modules.audit.repositories.knowledge_audit_repository import KnowledgeAuditRepository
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
        self._kb_repo = KnowledgeAuditRepository(session)

    async def get_feedback_summary(
        self,
        *,
        recent_limit: int = 5,
        since: datetime | None = None,
        until: datetime | None = None,
    ) -> FeedbackSummaryOut:
        """Thống kê đánh giá chất lượng phản hồi AI từ chuyên viên (mặc định toàn bộ thời gian)."""
        rating_counts = await self._fb_repo.count_by_rating(since, until)
        good_count = rating_counts.get("GOOD", 0)
        bad_count = rating_counts.get("BAD", 0)
        total = good_count + bad_count
        good_rate = round((good_count / total) * 100, 1) if total > 0 else 0.0

        reason_rows = await self._fb_repo.count_by_reason(since, until)
        top_reasons = [FeedbackReasonStatOut(reason=code, count=cnt) for code, cnt in reason_rows]

        recent_rows = await self._fb_repo.list_recent_bad(limit=recent_limit, since=since, until=until)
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

    async def export_xlsx(self, f: AuditLogFilter) -> bytes:
        """Xuất Excel (.xlsx) có định dạng: tiêu đề, header màu, freeze, auto-filter, tô màu trạng thái."""
        from openpyxl import Workbook  # noqa: PLC0415
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: PLC0415
        from openpyxl.utils import get_column_letter  # noqa: PLC0415

        rows = await self._eq.list_records_enriched(f)
        vn_tz = timezone(timedelta(hours=7))

        columns = [
            ("STT", 6), ("Thời gian", 20), ("Hệ thống", 11), ("Chủ thể", 14),
            ("Tên người dùng", 18), ("Công ty / Hồ sơ", 38), ("Mã số thuế", 15),
            ("Mã tra cứu", 20), ("Từ ngày", 12), ("Đến ngày", 12),
            ("Trạng thái", 16), ("Run ID", 38), ("Record ID", 38),
        ]
        status_vi = {
            "SUCCESS": ("Thành công", "C6EFCE", "006100"),
            "FAILED": ("Lỗi", "FFC7CE", "9C0006"),
            "NOT_FOUND": ("Không tìm thấy", "FFEB9C", "9C5700"),
            "TIMEOUT": ("Timeout", "FCE4D6", "C65911"),
        }

        wb = Workbook()
        ws = wb.active
        ws.title = "Nhật ký kiểm toán"
        n_cols = len(columns)
        last_col = get_column_letter(n_cols)

        def fmt_dt(v: Any) -> str:
            return v.astimezone(vn_tz).strftime("%d/%m/%Y %H:%M:%S") if v else ""

        def fmt_d(v: Any) -> str:
            if isinstance(v, date):
                return v.strftime("%d/%m/%Y")
            return v or ""

        range_txt = (
            f"{f.since.astimezone(vn_tz).strftime('%d/%m/%Y') if f.since else '...'}"
            f" → {f.until.astimezone(vn_tz).strftime('%d/%m/%Y') if f.until else '...'}"
        )

        ws.merge_cells(f"A1:{last_col}1")
        ws["A1"] = "NHẬT KÝ KIỂM TOÁN TRUY VẤN NGUỒN NGOÀI"
        ws["A1"].font = Font(bold=True, size=15, color="1F2937")
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 28

        ws.merge_cells(f"A2:{last_col}2")
        ws["A2"] = (
            f"Khoảng thời gian: {range_txt}   |   Tổng số bản ghi: {len(rows)}   |   "
            f"Xuất lúc: {datetime.now(UTC).astimezone(vn_tz).strftime('%d/%m/%Y %H:%M')}"
        )
        ws["A2"].font = Font(italic=True, size=10, color="6B7280")
        ws["A2"].alignment = Alignment(horizontal="center")

        header_row = 4
        thin = Side(style="thin", color="D1D5DB")
        border = Border(left=thin, right=thin, top=thin, bottom=thin)
        head_fill = PatternFill("solid", fgColor="1F2937")
        for idx, (name, width) in enumerate(columns, start=1):
            c = ws.cell(row=header_row, column=idx, value=name)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = head_fill
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = border
            ws.column_dimensions[get_column_letter(idx)].width = width
        ws.row_dimensions[header_row].height = 24

        zebra = PatternFill("solid", fgColor="F9FAFB")
        center_cols = {1, 2, 3, 4, 9, 10, 11}
        for i, row in enumerate(rows, start=1):
            is_user = row.user_id is not None
            label, bg, fg = status_vi.get(row.response_status or "", (row.response_status or "", None, None))
            values = [
                i,
                fmt_dt(row.queried_at),
                row.system_code,
                "Chuyên viên" if is_user else "AI Agent",
                (row.username or "") if is_user else "",
                row.company_name,
                str(row.tax_code or ""),
                str(row.lookup_key or ""),
                fmt_d(row.start_date),
                fmt_d(row.end_date),
                label,
                str(row.run_id) if row.run_id else "",
                str(row.record_id),
            ]
            r = header_row + i
            for col, val in enumerate(values, start=1):
                c = ws.cell(row=r, column=col, value=val)
                c.border = border
                c.alignment = Alignment(
                    horizontal="center" if col in center_cols else "left", vertical="center"
                )
                if i % 2 == 0:
                    c.fill = zebra
            if bg:
                sc = ws.cell(row=r, column=11)
                sc.fill = PatternFill("solid", fgColor=bg)
                sc.font = Font(bold=True, color=fg)

        ws.freeze_panes = ws.cell(row=header_row + 1, column=1)
        ws.auto_filter.ref = f"A{header_row}:{last_col}{header_row + max(len(rows), 1)}"
        ws.sheet_view.showGridLines = False
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    # ── Knowledge Base Version Audit (read-only) ─────────────────────────────

    async def list_kb_versions(self, f: KbAuditFilter) -> KbAuditVersionListOut:
        rows = await self._kb_repo.list_versions(f)
        total = await self._kb_repo.count_versions(f)
        return KbAuditVersionListOut(
            items=[_kb_row_to_item(r) for r in rows],
            total=total,
            offset=f.offset,
            limit=f.limit,
        )

    async def get_kb_summary(self, f: KbAuditFilter) -> KbAuditSummaryOut:
        data = await self._kb_repo.get_summary(f)
        return KbAuditSummaryOut(**data)

    async def get_kb_version_detail(self, version_id: uuid.UUID) -> KbAuditVersionDetailOut:
        row = await self._kb_repo.get_version_row(version_id)
        if row is None:
            raise NotFoundError(
                "Không tìm thấy phiên bản tài liệu Kho tri thức",
                details={"version_id": str(version_id)},
            )
        citation_rows = await self._kb_repo.list_citations_for_content(row.content_id)
        item = _kb_row_to_item(row)
        citations = [
            KbAuditCitationOut(
                citation_id=c.citation_id,
                run_id=c.run_id,
                turn_id=c.turn_id,
                workspace_id=c.workspace_id,
                application_id=c.application_id,
                company_name=c.company_name,
                tax_code=c.tax_code,
                user_query=c.user_query,
                quote_snippet=c.quote_snippet,
                page_number=c.page_number,
                cited_at=c.cited_at,
            )
            for c in citation_rows
        ]
        return KbAuditVersionDetailOut(**item.model_dump(), citations=citations)

    async def export_kb_csv(self, f: KbAuditFilter) -> AsyncGenerator[str, None]:
        rows = await self._kb_repo.list_versions(f)
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "version_id", "doc_id", "category_title", "title",
            "version_number", "latest_version_number", "effective_status",
            "effective_date", "expiry_date", "processing_status",
            "citation_count", "last_cited_at", "updated_by", "updated_at", "content_hash",
        ])
        yield output.getvalue()
        output.seek(0)
        output.truncate(0)

        for row in rows:
            item = _kb_row_to_item(row)
            writer.writerow([
                str(item.version_id),
                str(item.doc_id),
                item.category_title,
                item.title,
                item.version_number,
                item.latest_version_number,
                item.effective_status,
                item.effective_date or "",
                item.expiry_date or "",
                item.processing_status,
                item.citation_count,
                item.last_cited_at.isoformat() if item.last_cited_at else "",
                item.updated_by.username if item.updated_by else "",
                item.updated_at.isoformat(),
                item.content_hash,
            ])
            yield output.getvalue()
            output.seek(0)
            output.truncate(0)

    async def export_kb_xlsx(self, f: KbAuditFilter) -> bytes:
        from openpyxl import Workbook  # noqa: PLC0415
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: PLC0415
        from openpyxl.utils import get_column_letter  # noqa: PLC0415

        rows = await self._kb_repo.list_versions(f)
        vn_tz = timezone(timedelta(hours=7))

        columns = [
            ("STT", 6), ("Danh mục", 24), ("Tên phiên bản tài liệu", 44),
            ("Phiên bản", 12), ("Trạng thái hiệu lực", 20),
            ("Hiệu lực từ", 14), ("Hết hiệu lực", 14),
            ("Trạng thái xử lý", 16), ("Lượt Agent trích dẫn", 18),
            ("Người cập nhật", 18), ("Cập nhật lúc", 20), ("SHA-256", 18), ("Version ID", 38),
        ]
        eff_vi = {
            "ACTIVE": ("Đang áp dụng", "C6EFCE", "006100"),
            "SUPERSEDED": ("Bản cũ (Audit)", "E5E7EB", "374151"),
            "EXPIRED": ("Hết hiệu lực", "FFC7CE", "9C0006"),
            "UPCOMING": ("Chưa hiệu lực", "FFEB9C", "9C5700"),
        }

        wb = Workbook()
        ws = wb.active
        ws.title = "Kiểm toán Kho tri thức"
        last_col = get_column_letter(len(columns))

        ws.merge_cells(f"A1:{last_col}1")
        ws["A1"] = "NHẬT KÝ KIỂM TOÁN PHIÊN BẢN KHO TRI THỨC (KB)"
        ws["A1"].font = Font(bold=True, size=15, color="1F2937")
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 28

        ws.merge_cells(f"A2:{last_col}2")
        ws["A2"] = (
            f"Tổng số phiên bản: {len(rows)}   |   "
            f"Xuất lúc: {datetime.now(UTC).astimezone(vn_tz).strftime('%d/%m/%Y %H:%M')}"
        )
        ws["A2"].font = Font(italic=True, size=10, color="6B7280")
        ws["A2"].alignment = Alignment(horizontal="center")

        header_row = 4
        thin = Side(style="thin", color="D1D5DB")
        border = Border(left=thin, right=thin, top=thin, bottom=thin)
        head_fill = PatternFill("solid", fgColor="1F2937")
        for idx, (name, width) in enumerate(columns, start=1):
            c = ws.cell(row=header_row, column=idx, value=name)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = head_fill
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = border
            ws.column_dimensions[get_column_letter(idx)].width = width
        ws.row_dimensions[header_row].height = 24

        zebra = PatternFill("solid", fgColor="F9FAFB")
        center_cols = {1, 4, 5, 6, 7, 8, 9, 10, 11}
        for i, row in enumerate(rows, start=1):
            item = _kb_row_to_item(row)
            label, bg, fg = eff_vi.get(item.effective_status, (item.effective_status, None, None))
            values = [
                i,
                item.category_title,
                item.title,
                f"v{item.version_number} / v{item.latest_version_number}",
                label,
                item.effective_date or "",
                item.expiry_date or "",
                item.processing_status,
                item.citation_count,
                item.updated_by.username if item.updated_by else "Hệ thống / Seed",
                item.updated_at.astimezone(vn_tz).strftime("%d/%m/%Y %H:%M:%S"),
                item.content_hash[:12],
                str(item.version_id),
            ]
            r = header_row + i
            for col, val in enumerate(values, start=1):
                c = ws.cell(row=r, column=col, value=val)
                c.border = border
                c.alignment = Alignment(
                    horizontal="center" if col in center_cols else "left", vertical="center"
                )
                if i % 2 == 0:
                    c.fill = zebra
            if bg:
                sc = ws.cell(row=r, column=5)
                sc.fill = PatternFill("solid", fgColor=bg)
                sc.font = Font(bold=True, color=fg)

        ws.freeze_panes = ws.cell(row=header_row + 1, column=1)
        ws.auto_filter.ref = f"A{header_row}:{last_col}{header_row + max(len(rows), 1)}"
        ws.sheet_view.showGridLines = False

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()


def _kb_row_to_item(row: Any) -> KbAuditVersionItemOut:
    proc = row.processing_status
    proc_val = proc.value if hasattr(proc, "value") else str(proc)
    updated_by_id = getattr(row, "updated_by_id", None)
    updated_by_username = getattr(row, "updated_by_username", None)
    updated_by_ref = (
        AuditUserRef(user_id=updated_by_id, username=updated_by_username or "")
        if updated_by_id is not None
        else None
    )
    return KbAuditVersionItemOut(
        version_id=row.version_id,
        doc_id=row.doc_id,
        content_id=row.content_id,
        category_id=row.category_id,
        category_title=row.category_title,
        version_number=int(row.version_number),
        latest_version_number=int(row.latest_version_number),
        is_latest=int(row.version_number) == int(row.latest_version_number),
        title=row.title,
        effective_date=row.effective_date.isoformat() if isinstance(row.effective_date, date) else row.effective_date,
        expiry_date=row.expiry_date.isoformat() if isinstance(row.expiry_date, date) else row.expiry_date,
        effective_status=row.effective_status,
        processing_status=proc_val,
        content_hash=str(row.content_hash or "").strip(),
        mime_type=row.mime_type,
        file_size_bytes=int(row.file_size_bytes or 0),
        page_count=row.page_count,
        updated_at=row.updated_at,
        updated_by=updated_by_ref,
        citation_count=int(row.citation_count or 0),
        last_cited_at=row.last_cited_at,
    )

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
