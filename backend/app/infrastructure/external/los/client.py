from __future__ import annotations

from datetime import date
from uuid import UUID

from app.infrastructure.external.base_client import BaseExternalClient
from app.infrastructure.external.schemas import LosApplication


class HttpLosClient(BaseExternalClient):
    system_code = "LOS"

    # TODO(ban): chỉnh path/field theo hợp đồng API LOS thật.
    async def get_application(self, application_id: UUID) -> LosApplication | None:
        data = await self.get_json(f"/applications/{application_id}")
        return LosApplication.model_validate(data) if data else None

    async def list_applications(self, since: date | None = None) -> list[LosApplication]:
        data = await self.get_json("/applications", params={"since": since.isoformat()} if since else None)
        return [LosApplication.model_validate(x) for x in (data or [])]
