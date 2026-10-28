"""Client MOCK cho LOS - dữ liệu mô phỏng lấy từ thư mục seed/. TODO: implement."""
from datetime import date  # noqa: F401
from typing import Any  # noqa: F401


class MockLosClient:
    system_code = "LOS"

    async def list_applications(self) -> list[dict[str, Any]]:
        """Lấy danh sách hồ sơ vay từ LOS."""
        raise NotImplementedError

    async def aclose(self) -> None:
        return None
