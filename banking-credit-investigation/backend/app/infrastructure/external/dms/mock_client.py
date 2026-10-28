"""Client MOCK cho DMS - dữ liệu mô phỏng lấy từ thư mục seed/. TODO: implement."""
from datetime import date  # noqa: F401
from typing import Any  # noqa: F401


class MockDmsClient:
    system_code = "DMS"

    async def download_document(self, doc_id: str) -> bytes:
        """Tải file gốc hồ sơ vay từ DMS."""
        raise NotImplementedError

    async def aclose(self) -> None:
        return None
