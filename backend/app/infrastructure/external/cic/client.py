from __future__ import annotations

from app.infrastructure.external.base_client import BaseExternalClient
from app.infrastructure.external.schemas import CicReport


class HttpCicClient(BaseExternalClient):
    system_code = "CIC"

    # TODO(ban): chỉnh path/field theo hợp đồng API CIC thật.
    async def get_credit_report(self, tax_code: str) -> CicReport | None:
        data = await self.get_json(f"/credit-reports/{tax_code}")
        return CicReport.model_validate(data) if data else None
