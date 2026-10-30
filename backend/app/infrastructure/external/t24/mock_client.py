from __future__ import annotations

from datetime import date

from app.infrastructure.external.mock_data import load_seed
from app.infrastructure.external.schemas import T24Account


class MockT24Client:
    system_code = "T24"

    async def get_accounts(
        self, cif_code: str, start: date | None = None, end: date | None = None
    ) -> list[T24Account]:
        accounts = [T24Account.model_validate(a) for a in load_seed("t24/accounts.json") if a["cif_code"] == cif_code]
        for acc in accounts:
            acc.transactions = [
                t for t in acc.transactions if (not start or t.date >= start) and (not end or t.date <= end)
            ]
        return accounts

    async def ping(self) -> bool:
        return True
