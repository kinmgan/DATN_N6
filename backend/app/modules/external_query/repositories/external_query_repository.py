from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select

from app.infrastructure.base_repository import BaseRepository
from app.modules.external_query.models import ExternalQueryRecord, ExternalSourceSystem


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

    async def update(self, *a, **k):  # type: ignore[override]
        raise NotImplementedError("external_query_records là append-only")

    async def delete(self, *a, **k):  # type: ignore[override]
        raise NotImplementedError("external_query_records là append-only")
