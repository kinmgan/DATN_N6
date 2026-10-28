"""Client THẬT cho CIC (chỉ đọc). TODO: implement khi có đặc tả API."""
from datetime import date  # noqa: F401
from typing import Any  # noqa: F401

from app.core.config import settings
from app.infrastructure.external.base_client import BaseExternalClient


class CicClient(BaseExternalClient):
    system_code = "CIC"

    def __init__(self) -> None:
        super().__init__(settings.cic_base_url, settings.cic_api_key)

    async def get_credit_history(self, tax_code: str, start_date: date | None = None, end_date: date | None = None) -> dict[str, Any]:
        """Tra cứu lịch sử nợ / nhóm nợ theo MST."""
        raise NotImplementedError
