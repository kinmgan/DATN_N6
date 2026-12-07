"""Redis giả trong bộ nhớ, đủ cho checkpoint và khoá run (AI-03)."""

from __future__ import annotations


class FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def set(self, key: str, value: str, ex: int | None = None, nx: bool = False):
        if nx and key in self.data:
            return None
        self.data[key] = value
        return True

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def mget(self, keys: list[str]) -> list[str | None]:
        return [self.data.get(k) for k in keys]

    async def delete(self, key: str) -> None:
        self.data.pop(key, None)

    async def eval(self, script: str, numkeys: int, key: str, token: str, *args) -> int:
        """Chỉ mô phỏng hai script so token rồi gia hạn / xoá."""
        if self.data.get(key) != token:
            return 0
        if "'del'" in script:
            del self.data[key]
        return 1
