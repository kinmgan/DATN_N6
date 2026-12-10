"""Truy vấn chỉ đọc (READ-ONLY) cho trang "Hiệu năng AI": percentile / chuỗi thời gian / lỗi / drill-down.

Nguồn: `turn_metrics` (số đo) join `interaction_turns` (trạng thái), `investigation_runs` (lý do dừng, số bước).
Cột số đo NULL (không đo được) bị loại khỏi percentile của mốc đó, KHÔNG tính là 0.
"""

from __future__ import annotations

import uuid
from typing import Any, Literal

from sqlalchemy import ColumnElement, Select, Text, func, literal_column, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import TerminationReason, TurnStatus
from app.modules.audit.dtos.performance import PerformanceFilter
from app.modules.audit.models.turn_metrics import TurnMetrics
from app.modules.conversation.models.conversation_thread import ConversationThread
from app.modules.conversation.models.feedback import Feedback
from app.modules.conversation.models.interaction_turn import InteractionTurn
from app.modules.external_query.models import ExternalQueryRecord, ExternalSourceSystem
from app.modules.identity.models.user import User
from app.modules.investigation.models import InvestigationRun

# Lý do dừng coi là "bình thường"; các lý do còn lại (và lượt FAILED) tính là có vấn đề
HEALTHY_TERMINATIONS = (TerminationReason.GOAL_REACHED, TerminationReason.ANSWERED_FROM_CONTEXT)
_PCT = literal_column("ARRAY[0.5, 0.95, 0.99]")

SortField = Literal["total_ms", "last_text_ms", "first_text_ms", "created_at"]
TurnFilter = Literal["slowest", "errors", "all"]


def _bucket_expr(column: Any, bucket: str) -> Any:
    """Cắt mốc thời gian theo giờ/ngày tính theo UTC (kết quả là timestamp không múi giờ = UTC)."""
    return func.date_trunc(bucket, func.timezone("UTC", column))


def _is_problem() -> ColumnElement[bool]:
    return or_(
        InteractionTurn.status == TurnStatus.FAILED,
        InvestigationRun.termination_reason.not_in(HEALTHY_TERMINATIONS)
        & InvestigationRun.termination_reason.is_not(None),
    )


class PerformanceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ---- helpers ------------------------------------------------------------

    @staticmethod
    def _conditions(f: PerformanceFilter, *, with_models: bool = True) -> list[ColumnElement[bool]]:
        conds: list[ColumnElement[bool]] = [
            TurnMetrics.created_at >= f.since,
            TurnMetrics.created_at <= f.until,
        ]
        if f.origin != "ALL":
            conds.append(TurnMetrics.origin == f.origin)
        if with_models and f.models:
            conds.append(TurnMetrics.model_name.in_(f.models))
        return conds

    @staticmethod
    def _joined(stmt: Select[Any]) -> Select[Any]:
        return (
            stmt.select_from(TurnMetrics)
            .join(InteractionTurn, InteractionTurn.turn_id == TurnMetrics.turn_id)
            .outerjoin(InvestigationRun, InvestigationRun.run_id == TurnMetrics.run_id)
        )

    # ---- summary ------------------------------------------------------------

    async def summary(self, f: PerformanceFilter) -> dict[str, Any]:
        def pct(col: Any) -> Any:
            return func.percentile_cont(_PCT).within_group(col)

        measured = TurnMetrics.thinking_ms.is_not(None)
        stmt = self._joined(
            select(
                func.count().label("turns"),
                func.count(TurnMetrics.ttft_ms).label("n_ttft"),
                func.count(TurnMetrics.first_text_ms).label("n_first"),
                func.count(TurnMetrics.last_text_ms).label("n_last"),
                pct(TurnMetrics.ttft_ms).label("ttft"),
                pct(TurnMetrics.first_text_ms).label("first_text"),
                pct(TurnMetrics.last_text_ms).label("last_text"),
                pct(TurnMetrics.total_ms).label("total"),
                func.avg(InvestigationRun.iteration_steps).label("avg_steps"),
                func.avg(TurnMetrics.thinking_ms).label("avg_thinking"),
                func.avg(TurnMetrics.generating_ms).label("avg_generating"),
                func.avg(TurnMetrics.tool_ms).filter(measured).label("avg_tool"),
                func.avg(TurnMetrics.total_ms).filter(measured).label("avg_total_measured"),
            )
        ).where(*self._conditions(f))
        row = (await self.session.execute(stmt)).one()

        status_stmt = self._joined(select(InteractionTurn.status, func.count())).where(
            *self._conditions(f)
        ).group_by(InteractionTurn.status)
        by_status = {
            (s.value if hasattr(s, "value") else str(s)): int(n)
            for s, n in (await self.session.execute(status_stmt)).all()
        }
        return {"row": row, "by_status": by_status}

    # ---- timeseries ---------------------------------------------------------

    async def timeseries(self, f: PerformanceFilter, bucket: str) -> list[Any]:
        def p95(col: Any) -> Any:
            return func.percentile_cont(0.95).within_group(col)

        bucket_col = _bucket_expr(TurnMetrics.created_at, bucket).label("bucket_start")
        stmt = (
            self._joined(
                select(
                    bucket_col,
                    func.count().label("turns"),
                    func.count().filter(InteractionTurn.status == TurnStatus.FAILED).label("failed"),
                    p95(TurnMetrics.ttft_ms).label("ttft_p95"),
                    p95(TurnMetrics.first_text_ms).label("first_text_p95"),
                    p95(TurnMetrics.last_text_ms).label("last_text_p95"),
                    p95(TurnMetrics.total_ms).label("total_p95"),
                    func.avg(TurnMetrics.thinking_ms).label("thinking"),
                    func.avg(TurnMetrics.generating_ms).label("generating"),
                    func.avg(TurnMetrics.tool_ms).filter(TurnMetrics.thinking_ms.is_not(None)).label("tool"),
                )
            )
            .where(*self._conditions(f))
            .group_by(bucket_col)
            .order_by(bucket_col)
        )
        return list((await self.session.execute(stmt)).all())

    # ---- lỗi ----------------------------------------------------------------

    async def termination_counts(self, f: PerformanceFilter) -> list[tuple[str, int]]:
        stmt = (
            self._joined(select(InvestigationRun.termination_reason, func.count()))
            .where(*self._conditions(f), InvestigationRun.termination_reason.is_not(None))
            .group_by(InvestigationRun.termination_reason)
            .order_by(func.count().desc())
        )
        return [
            (r.value if hasattr(r, "value") else str(r), int(n))
            for r, n in (await self.session.execute(stmt)).all()
        ]

    async def error_series(self, f: PerformanceFilter, bucket: str) -> list[tuple[Any, str, int]]:
        bucket_col = _bucket_expr(TurnMetrics.created_at, bucket).label("bucket_start")
        # Lượt FAILED không có run (lỗi sớm) coi như SYSTEM_CRASH
        reason_text = func.coalesce(
            InvestigationRun.termination_reason.cast(Text), TerminationReason.SYSTEM_CRASH.value
        )
        stmt = (
            self._joined(select(bucket_col, reason_text.label("reason"), func.count()))
            .where(*self._conditions(f), _is_problem())
            .group_by(bucket_col, reason_text)
            .order_by(bucket_col)
        )
        return [(b, str(r), int(n)) for b, r, n in (await self.session.execute(stmt)).all()]

    async def external_source_errors(self, f: PerformanceFilter) -> list[Any]:
        status = ExternalQueryRecord.response_status
        stmt = (
            select(
                ExternalSourceSystem.system_code,
                func.count().label("calls"),
                func.count().filter(status == "FAILED").label("failed"),
                func.count().filter(status == "TIMEOUT").label("timeout"),
            )
            .select_from(ExternalQueryRecord)
            .join(
                ExternalSourceSystem,
                ExternalSourceSystem.external_source_system_id == ExternalQueryRecord.external_source_system_id,
            )
            .where(ExternalQueryRecord.queried_at >= f.since, ExternalQueryRecord.queried_at <= f.until)
            .group_by(ExternalSourceSystem.system_code)
            .order_by(ExternalSourceSystem.system_code)
        )
        return list((await self.session.execute(stmt)).all())

    # ---- drill-down theo lượt ----------------------------------------------

    def _turn_columns(self) -> list[Any]:
        return [
            TurnMetrics,
            InteractionTurn.user_query,
            InteractionTurn.status.label("turn_status"),
            InvestigationRun.termination_reason,
            InvestigationRun.iteration_steps,
        ]

    async def list_turns(
        self,
        f: PerformanceFilter,
        *,
        turn_filter: TurnFilter,
        sort: SortField,
        offset: int,
        limit: int,
    ) -> tuple[list[Any], int]:
        conds = self._conditions(f)
        if turn_filter == "errors":
            conds.append(_is_problem())
        total = (
            await self.session.execute(self._joined(select(func.count())).where(*conds))
        ).scalar_one()
        sort_col = getattr(TurnMetrics, sort)
        stmt = (
            self._joined(select(*self._turn_columns()))
            .where(*conds)
            .order_by(sort_col.desc().nulls_last(), TurnMetrics.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).all()), int(total)

    async def get_turn(self, turn_id: uuid.UUID) -> Any | None:
        stmt = (
            self._joined(
                select(
                    *self._turn_columns(),
                    ConversationThread.workspace_id,
                )
            )
            .join(ConversationThread, ConversationThread.thread_id == InteractionTurn.thread_id)
            .where(TurnMetrics.turn_id == turn_id)
        )
        return (await self.session.execute(stmt)).first()

    async def feedbacks_of_turn(self, turn_id: uuid.UUID) -> list[Any]:
        stmt = (
            select(Feedback.rating, Feedback.reasons, Feedback.comment, Feedback.created_at, User.username)
            .join(User, User.user_id == Feedback.user_id)
            .where(Feedback.turn_id == turn_id)
            .order_by(Feedback.created_at.desc())
        )
        return list((await self.session.execute(stmt)).all())

    # ---- danh sách mô hình đang có số đo (cho bộ lọc) --------------------------

    async def distinct_models(self, f: PerformanceFilter) -> list[str]:
        stmt = (
            select(TurnMetrics.model_name)
            .where(*self._conditions(f, with_models=False), TurnMetrics.model_name.is_not(None))
            .distinct()
        )
        return sorted(str(m) for (m,) in (await self.session.execute(stmt)).all())

