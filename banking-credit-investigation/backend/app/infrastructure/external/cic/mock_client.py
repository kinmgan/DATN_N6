"""Client MOCK cho CIC - dữ liệu mô phỏng lấy từ thư mục seed/. TODO: implement."""
from datetime import date  # noqa: F401
from typing import Any  # noqa: F401


class MockCicClient:
    system_code = "CIC"

    async def get_credit_history(self, tax_code: str, start_date: date | None = None, end_date: date | None = None) -> dict[str, Any]:
        """Tra cứu lịch sử nợ / nhóm nợ theo MST."""
        raise NotImplementedError

    async def aclose(self) -> None:
        return None
