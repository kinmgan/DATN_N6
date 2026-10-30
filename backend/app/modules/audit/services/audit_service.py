from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.external_query.models import ExternalQueryRecord
from app.modules.external_query.services.external_query_service import ExternalQueryService


class AuditService:
    """UC-04: xem nhật ký truy cập nguồn ngoài của người dùng và AI Agent.

    Nhật ký chính là `external_query_records` (append-only, trigger DB chặn UPDATE/DELETE).
    Module audit đi qua ExternalQueryService, không đụng repository/model của module khác.
    """

    def __init__(self, session: AsyncSession):
        self._eq = ExternalQueryService(session)

    async def list_external_access_logs(self, **filters: Any) -> list[ExternalQueryRecord]:
        return await self._eq.list_records(**filters)
