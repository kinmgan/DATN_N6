from __future__ import annotations

from datetime import date

from app.infrastructure.external.base_client import BaseExternalClient
from app.infrastructure.external.schemas import T24Account


class HttpT24Client(BaseExternalClient):
    system_code = "T24"

    # TODO(ban): chỉnh path/field theo hợp đồng API T24 thật.
    async def get_accounts(
        self, cif_code: str, start: date | None = None, end: date | None = None
    ) -> list[T24Account]:
        params = {k: v.isoformat() for k, v in (("start", start), ("end", end)) if v}
        data = await self.get_json(f"/customers/{cif_code}/accounts", params=params or None)
        return [T24Account.model_validate(x) for x in (data or [])]
