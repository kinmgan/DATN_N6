from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Row, func, select
from sqlalchemy.orm import aliased

from app.infrastructure.base_repository import BaseRepository
from app.modules.external_query.models import ExternalQueryRecord, ExternalSourceSystem

if TYPE_CHECKING:
    from app.modules.audit.dtos.audit import AuditLogFilter


class ExternalSourceSystemRepository(BaseRepository[ExternalSourceSystem]):
    model = ExternalSourceSystem

    async def get_by_code(self, system_code: str) -> ExternalSourceSystem | None:
        return await self.session.scalar(
            select(ExternalSourceSystem).where(ExternalSourceSystem.system_code == system_code.upper())
        )


class ExternalQueryRecordRepository(BaseRepository[ExternalQueryRecord]):
    """APPEND-ONLY: không có update/delete (DB cũng chặn bằng trigger)."""

    model = ExternalQueryRecord

    async def search(
        self,
        *,
        workspace_id: uuid.UUID | None = None,
        system_code: str | None = None,
        user_id: uuid.UUID | None = None,
        run_id: uuid.UUID | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> list[ExternalQueryRecord]:
        stmt = select(ExternalQueryRecord)
        if system_code:
            stmt = stmt.join(
                ExternalSourceSystem,
                ExternalSourceSystem.external_source_system_id == ExternalQueryRecord.external_source_system_id,
            ).where(ExternalSourceSystem.system_code == system_code.upper())
        for col, val in (
            (ExternalQueryRecord.workspace_id, workspace_id),
            (ExternalQueryRecord.user_id, user_id),
            (ExternalQueryRecord.run_id, run_id),
        ):
            if val is not None:
                stmt = stmt.where(col == val)
        if since:
            stmt = stmt.where(ExternalQueryRecord.queried_at >= since)
        if until:
            stmt = stmt.where(ExternalQueryRecord.queried_at < until)
        stmt = stmt.order_by(ExternalQueryRecord.queried_at.desc()).offset(offset).limit(limit)
        return list((await self.session.scalars(stmt)).all())

    async def get_latest_usable_record(
        self,
        *,
        workspace_id: uuid.UUID,
        system_code: str,
        lookup_key: str,
        full_snapshot_only: bool = False,
        exact_range: tuple[date, date] | None = None,
    ) -> ExternalQueryRecord | None:
        """Bản ghi snapshot khả dụng mới nhất (SUCCESS/NOT_FOUND) của workspace cho 1 nguồn + khóa tra cứu.

        FAILED/TIMEOUT không bao giờ được dùng làm cache. `full_snapshot_only=True` (T24) chỉ lấy
        bản ghi không có khoảng ngày (start_date/end_date đều NULL). `exact_range` (fallback cho bản ghi
        cũ) chỉ lấy bản ghi có đúng khoảng ngày đó.
        """
        stmt = (
            select(ExternalQueryRecord)
            .join(
                ExternalSourceSystem,
                ExternalSourceSystem.external_source_system_id == ExternalQueryRecord.external_source_system_id,
            )
            .where(
                ExternalSourceSystem.system_code == system_code.upper(),
                ExternalQueryRecord.workspace_id == workspace_id,
                ExternalQueryRecord.lookup_key == lookup_key,
                ExternalQueryRecord.response_status.in_(("SUCCESS", "NOT_FOUND")),
            )
        )
        if full_snapshot_only:
            stmt = stmt.where(
                ExternalQueryRecord.start_date.is_(None),
                ExternalQueryRecord.end_date.is_(None),
            )
        if exact_range is not None:
            stmt = stmt.where(
                ExternalQueryRecord.start_date == exact_range[0],
                ExternalQueryRecord.end_date == exact_range[1],
            )
        stmt = stmt.order_by(ExternalQueryRecord.queried_at.desc()).limit(1)
        row = await self.session.scalar(stmt)
        return row if isinstance(row, ExternalQueryRecord) else None

    async def lock_and_count_calls_since(
        self, *, workspace_id: uuid.UUID, system_code: str, since: datetime
    ) -> int:
        """Khoá (workspace, nguồn) tới hết transaction rồi đếm số lần đã gọi live từ `since`.

        Advisory lock chống 2 request cùng đọc "còn hạn mức" rồi cùng gọi. Mỗi dòng trong bảng là một lần
        gọi live (đọc cache không ghi dòng); dòng `not_sent` (circuit breaker chặn) không tính.
        """
        await self.session.execute(
            select(func.pg_advisory_xact_lock(func.hashtext(f"extq:{workspace_id}:{system_code}")))
        )
        stmt = (
            select(func.count())
            .select_from(ExternalQueryRecord)
            .join(
                ExternalSourceSystem,
                ExternalSourceSystem.external_source_system_id == ExternalQueryRecord.external_source_system_id,
            )
            .where(
                ExternalSourceSystem.system_code == system_code.upper(),
                ExternalQueryRecord.workspace_id == workspace_id,
                ExternalQueryRecord.queried_at >= since,
                ExternalQueryRecord.response_result["not_sent"].astext.is_distinct_from("true"),
            )
        )
        return int(await self.session.scalar(stmt) or 0)

    async def update(self, *a, **k):  # type: ignore[override]
        raise NotImplementedError("external_query_records là append-only")

    async def delete(self, *a, **k):  # type: ignore[override]
        raise NotImplementedError("external_query_records là append-only")

    # ------------------------------------------------------------------
    # Các hàm enriched dành riêng cho UC-04 Audit Log (Admin Portal)
    # KHÔNG sửa hàm search() cũ — các module khác đang dùng.
    # ------------------------------------------------------------------

    def _build_enriched_base(self, f: AuditLogFilter):
        """Xây dựng SELECT enriched + WHERE cho cả search/count/summary.

        JOIN path:
            external_query_records
            → external_source_systems          (system_code, system_name)
            → users                            (username — nullable khi actor là AGENT)
            → workspaces                       (workspace_id)
            → credit_applications              (application_id)
            → companies                        (company_name, tax_code)

        Import lazy để tránh circular — các model import ở trong hàm.
        """
        from app.modules.credit.models import Company, CreditApplication  # noqa: PLC0415
        from app.modules.identity.models import User  # noqa: PLC0415
        from app.modules.workspace.models import Workspace  # noqa: PLC0415

        eqr = ExternalQueryRecord
        ess = ExternalSourceSystem
        usr = aliased(User, name="usr")
        ws = aliased(Workspace, name="ws")
        app = aliased(CreditApplication, name="app")
        co = aliased(Company, name="co")

        stmt = (
            select(
                eqr.record_id,
                eqr.queried_at,
                eqr.user_id,
                eqr.run_id,
                eqr.lookup_key,
                eqr.start_date,
                eqr.end_date,
                eqr.response_status,
                eqr.workspace_id,
                ess.system_code,
                ess.system_name,
                usr.username,
                ws.credit_application_id.label("application_id"),
                co.company_name,
                co.tax_code,
            )
            .join(ess, ess.external_source_system_id == eqr.external_source_system_id)
            .outerjoin(usr, usr.user_id == eqr.user_id)
            .join(ws, ws.workspace_id == eqr.workspace_id)
            .join(app, app.application_id == ws.credit_application_id)
            .join(co, co.company_id == app.company_id)
        )

        # --- Filters ---
        if f.since:
            stmt = stmt.where(eqr.queried_at >= f.since)
        if f.until:
            stmt = stmt.where(eqr.queried_at < f.until)
        if f.system_codes:
            stmt = stmt.where(ess.system_code.in_(f.system_codes))
        if f.actor_type == "USER":
            stmt = stmt.where(eqr.user_id.isnot(None))
        elif f.actor_type == "AGENT":
            stmt = stmt.where(eqr.user_id.is_(None))
        if f.user_id:
            stmt = stmt.where(eqr.user_id == f.user_id)
        if f.workspace_id:
            stmt = stmt.where(eqr.workspace_id == f.workspace_id)
        if f.workspace_q:
            # Escape ký tự đặc biệt ILIKE
            q = f.workspace_q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            stmt = stmt.where(co.company_name.ilike(f"%{q}%") | co.tax_code.ilike(f"%{q}%"))
        if f.statuses:
            stmt = stmt.where(eqr.response_status.in_(f.statuses))
        if f.lookup_key:
            lk = f.lookup_key.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            stmt = stmt.where(eqr.lookup_key.ilike(f"%{lk}%"))
        if f.run_id:
            stmt = stmt.where(eqr.run_id == f.run_id)

        return stmt

    async def search_enriched(self, f: AuditLogFilter) -> list[Row[Any]]:
        """Truy vấn enriched có JOIN đầy đủ, áp filter, ORDER BY, OFFSET/LIMIT."""
        stmt = self._build_enriched_base(f)
        order_col = ExternalQueryRecord.queried_at
        stmt = stmt.order_by(order_col.asc() if f.sort == "asc" else order_col.desc())
        stmt = stmt.offset(f.offset).limit(f.limit)
        result = await self.session.execute(stmt)
        return list(result.all())

    async def count_enriched(self, f: AuditLogFilter) -> int:
        """COUNT(*) cùng điều kiện WHERE (không ORDER/LIMIT), dùng cho total pagination."""
        sub = self._build_enriched_base(f).subquery()
        stmt = select(func.count()).select_from(sub)
        return int(await self.session.scalar(stmt) or 0)

    async def summary_enriched(self, f: AuditLogFilter) -> dict[str, Any]:
        """3 GROUP BY nhỏ: by_system, by_actor, by_status.

        Chạy 3 query độc lập để tránh PIVOT phức tạp — dataset thường nhỏ (<10k/query).
        """
        from app.modules.credit.models import Company, CreditApplication  # noqa: PLC0415
        from app.modules.identity.models import User  # noqa: PLC0415
        from app.modules.workspace.models import Workspace  # noqa: PLC0415

        eqr = ExternalQueryRecord
        ess = ExternalSourceSystem
        usr = aliased(User, name="usr_s")
        ws = aliased(Workspace, name="ws_s")
        app = aliased(CreditApplication, name="app_s")
        co = aliased(Company, name="co_s")

        def _base_join():
            return (
                select()
                .select_from(eqr)
                .join(ess, ess.external_source_system_id == eqr.external_source_system_id)
                .outerjoin(usr, usr.user_id == eqr.user_id)
                .join(ws, ws.workspace_id == eqr.workspace_id)
                .join(app, app.application_id == ws.credit_application_id)
                .join(co, co.company_id == app.company_id)
            )

        def _apply_where(stmt):
            if f.since:
                stmt = stmt.where(eqr.queried_at >= f.since)
            if f.until:
                stmt = stmt.where(eqr.queried_at < f.until)
            if f.system_codes:
                stmt = stmt.where(ess.system_code.in_(f.system_codes))
            if f.actor_type == "USER":
                stmt = stmt.where(eqr.user_id.isnot(None))
            elif f.actor_type == "AGENT":
                stmt = stmt.where(eqr.user_id.is_(None))
            if f.user_id:
                stmt = stmt.where(eqr.user_id == f.user_id)
            if f.workspace_id:
                stmt = stmt.where(eqr.workspace_id == f.workspace_id)
            if f.workspace_q:
                q = f.workspace_q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                stmt = stmt.where(co.company_name.ilike(f"%{q}%") | co.tax_code.ilike(f"%{q}%"))
            if f.statuses:
                stmt = stmt.where(eqr.response_status.in_(f.statuses))
            if f.lookup_key:
                lk = f.lookup_key.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                stmt = stmt.where(eqr.lookup_key.ilike(f"%{lk}%"))
            if f.run_id:
                stmt = stmt.where(eqr.run_id == f.run_id)
            return stmt

        # by_system
        stmt_sys = _apply_where(
            _base_join().add_columns(ess.system_code, func.count().label("cnt")).group_by(ess.system_code)
        )
        rows_sys = (await self.session.execute(stmt_sys)).all()
        by_system = {r.system_code: r.cnt for r in rows_sys}

        # by_actor (USER nếu user_id IS NOT NULL, AGENT nếu không)
        # Dùng 2 query COUNT đơn giản hơn CASE WHEN
        stmt_user_cnt = _apply_where(
            _base_join().add_columns(func.count().label("cnt")).where(eqr.user_id.isnot(None))
        )
        stmt_agent_cnt = _apply_where(
            _base_join().add_columns(func.count().label("cnt")).where(eqr.user_id.is_(None))
        )
        user_cnt = int(await self.session.scalar(stmt_user_cnt.with_only_columns(func.count())) or 0)
        agent_cnt = int(await self.session.scalar(stmt_agent_cnt.with_only_columns(func.count())) or 0)
        by_actor = {"USER": user_cnt, "AGENT": agent_cnt}

        # by_status
        stmt_status = _apply_where(
            _base_join()
            .add_columns(eqr.response_status, func.count().label("cnt"))
            .group_by(eqr.response_status)
        )
        rows_status = (await self.session.execute(stmt_status)).all()
        by_status = {(r.response_status or "UNKNOWN"): r.cnt for r in rows_status}

        total = user_cnt + agent_cnt
        return {"total": total, "by_system": by_system, "by_actor": by_actor, "by_status": by_status}

    async def get_detail(self, record_id: uuid.UUID) -> Row[Any] | None:
        """Lấy 1 bản ghi enriched + response_result + run_turn (câu hỏi chuyên viên khởi tạo run).

        Join thêm:
            external_query_records.run_id → investigation_runs.run_id
                ← interaction_turns.investigation_run_id  (UNIQUE, 1-1)
            → interaction_turns.user_query = run_turn
        """
        from app.modules.conversation.models.interaction_turn import InteractionTurn  # noqa: PLC0415
        from app.modules.credit.models import Company, CreditApplication  # noqa: PLC0415
        from app.modules.identity.models import User  # noqa: PLC0415
        from app.modules.investigation.models.investigation_run import InvestigationRun  # noqa: PLC0415
        from app.modules.workspace.models import Workspace  # noqa: PLC0415

        eqr = ExternalQueryRecord
        ess = ExternalSourceSystem
        usr = aliased(User, name="usr")
        ws = aliased(Workspace, name="ws")
        app = aliased(CreditApplication, name="app")
        co = aliased(Company, name="co")
        inv = aliased(InvestigationRun, name="inv")
        turn = aliased(InteractionTurn, name="turn")

        stmt = (
            select(
                eqr.record_id,
                eqr.queried_at,
                eqr.user_id,
                eqr.run_id,
                eqr.lookup_key,
                eqr.start_date,
                eqr.end_date,
                eqr.response_status,
                eqr.response_result,
                eqr.workspace_id,
                ess.system_code,
                ess.system_name,
                usr.username,
                ws.credit_application_id.label("application_id"),
                co.company_name,
                co.tax_code,
                turn.user_query.label("run_turn"),
            )
            .join(ess, ess.external_source_system_id == eqr.external_source_system_id)
            .outerjoin(usr, usr.user_id == eqr.user_id)
            .join(ws, ws.workspace_id == eqr.workspace_id)
            .join(app, app.application_id == ws.credit_application_id)
            .join(co, co.company_id == app.company_id)
            .outerjoin(inv, inv.run_id == eqr.run_id)
            .outerjoin(turn, turn.investigation_run_id == inv.run_id)
            .where(eqr.record_id == record_id)
        )
        result = await self.session.execute(stmt)
        return result.first()
