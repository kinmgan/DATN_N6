"""Interface cho Tool của Agent. Tool cụ thể bổ sung khi thiết kế agent. Mọi tool là READ-ONLY (NFR-002)."""
from abc import ABC, abstractmethod
from typing import Any


class BaseTool(ABC):
    name: str
    description: str

    @abstractmethod
    async def run(self, **kwargs: Any) -> Any: ...
