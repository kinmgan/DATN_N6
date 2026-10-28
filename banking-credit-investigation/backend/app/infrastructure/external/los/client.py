"""Client THẬT cho LOS (chỉ đọc). TODO: implement khi có đặc tả API."""
from datetime import date  # noqa: F401
from typing import Any  # noqa: F401

from app.core.config import settings
from app.infrastructure.external.base_client import BaseExternalClient


class LosClient(BaseExternalClient):
    system_code = "LOS"

    def __init__(self) -> None:
        super().__init__(settings.los_base_url, settings.los_api_key)

    async def list_applications(self) -> list[dict[str, Any]]:
        """Lấy danh sách hồ sơ vay từ LOS."""
        raise NotImplementedError
