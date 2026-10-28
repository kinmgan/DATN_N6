"""Client THẬT cho T24 (chỉ đọc). TODO: implement khi có đặc tả API."""
from datetime import date  # noqa: F401
from typing import Any  # noqa: F401

from app.core.config import settings
from app.infrastructure.external.base_client import BaseExternalClient


class T24Client(BaseExternalClient):
    system_code = "T24"

    def __init__(self) -> None:
        super().__init__(settings.t24_base_url, settings.t24_api_key)

    async def get_account_summary(self, cif_code: str, tax_code: str | None = None) -> dict[str, Any]:
        """Tra cứu số dư, hạn mức, sao kê theo CIF."""
        raise NotImplementedError
