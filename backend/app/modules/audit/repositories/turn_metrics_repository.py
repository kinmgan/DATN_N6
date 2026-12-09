"""Ghi `turn_metrics` (upsert theo `turn_id`) - best-effort, không bao giờ làm hỏng lượt hỏi."""

from __future__ import annotations

import logging
import uuid

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import session_scope
from app.modules.audit.models.turn_metrics import TurnMetrics
from app.modules.audit.services.turn_metrics import TurnMetricsValues

logger = logging.getLogger(__name__)


class TurnMetricsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def upsert(
        self,
        *,
        turn_id: uuid.UUID,
        run_id: uuid.UUID | None,
        model_name: str | None,
        values: TurnMetricsValues,
        origin: str = "CHAT",
    ) -> None:
        row = {
            "origin": origin,
            "turn_id": turn_id,
            "run_id": run_id,
            "model_name": model_name,
            "ttft_ms": values.ttft_ms,
            "first_text_ms": values.first_text_ms,
            "last_text_ms": values.last_text_ms,
            "total_ms": values.total_ms,
            "thinking_ms": values.thinking_ms,
            "generating_ms": values.generating_ms,
            "tool_ms": values.tool_ms,
            "llm_calls": values.llm_calls,
            "tool_calls": values.tool_calls,
        }
        stmt = pg_insert(TurnMetrics).values(**row)
        update_cols = {k: v for k, v in row.items() if k != "turn_id"}
        update_cols["created_at"] = stmt.excluded.created_at
        stmt = stmt.on_conflict_do_update(index_elements=[TurnMetrics.turn_id], set_=update_cols)
        await self.session.execute(stmt)


async def record_turn_metrics(
    *,
    turn_id: uuid.UUID,
    run_id: uuid.UUID | None,
    model_name: str | None,
    values: TurnMetricsValues,
    origin: str = "CHAT",
) -> None:
    """Ghi trong transaction riêng, nuốt mọi lỗi (chỉ cảnh báo): số đo không được làm hỏng lượt hỏi."""
    try:
        async with session_scope() as session:
            await TurnMetricsRepository(session).upsert(
                turn_id=turn_id, run_id=run_id, model_name=model_name, values=values, origin=origin
            )
    except Exception:
        logger.warning("turn_metrics_write_failed", extra={"turn_id": str(turn_id)}, exc_info=True)
