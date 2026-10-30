from __future__ import annotations

from app.infrastructure.external.mock_data import load_seed
from app.infrastructure.external.schemas import CicReport


class MockCicClient:
    system_code = "CIC"

    async def get_credit_report(self, tax_code: str) -> CicReport | None:
        for r in load_seed("cic/credit_reports.json"):
            if r["tax_code"] == tax_code:
                return CicReport.model_validate(r)
        return None

    async def ping(self) -> bool:
        return True
