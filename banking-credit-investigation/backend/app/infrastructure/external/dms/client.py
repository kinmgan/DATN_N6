"""Client THẬT cho DMS (chỉ đọc). TODO: implement khi có đặc tả API."""
from datetime import date  # noqa: F401
from typing import Any  # noqa: F401

from app.core.config import settings
from app.infrastructure.external.base_client import BaseExternalClient


class DmsClient(BaseExternalClient):
    system_code = "DMS"

    def __init__(self) -> None:
        super().__init__(settings.dms_base_url, settings.dms_api_key)

    async def download_document(self, doc_id: str) -> bytes:
        """Tải file gốc hồ sơ vay từ DMS."""
        raise NotImplementedError
