"""Client MOCK cho T24 - dữ liệu mô phỏng lấy từ thư mục seed/. TODO: implement."""
from datetime import date  # noqa: F401
from typing import Any  # noqa: F401


class MockT24Client:
    system_code = "T24"

    async def get_account_summary(self, cif_code: str, tax_code: str | None = None) -> dict[str, Any]:
        """Tra cứu số dư, hạn mức, sao kê theo CIF."""
        raise NotImplementedError

    async def aclose(self) -> None:
        return None
