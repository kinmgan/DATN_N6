from __future__ import annotations

from datetime import date
from uuid import UUID

from app.infrastructure.external.mock_data import load_seed
from app.infrastructure.external.schemas import LosApplication


class MockLosClient:
    system_code = "LOS"

    async def get_application(self, application_id: UUID) -> LosApplication | None:
        for a in await self.list_applications():
            if a.application_id == application_id:
                return a
        return None

    async def list_applications(self, since: date | None = None) -> list[LosApplication]:
        return [LosApplication.model_validate(x) for x in load_seed("los/applications.json")]

    async def ping(self) -> bool:
        return True
