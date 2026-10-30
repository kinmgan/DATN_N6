"""Lớp nền cho tool của agent. Các tool cụ thể (search_knowledge, query_cic, calculator...) bổ sung sau.

Quy tắc (NFR-002/004): tool CHỈ ĐỌC; mọi lần gọi nguồn ngoài phải ghi nhật ký qua
ExternalQueryService.record_query; phép tính số liệu dùng tool tính toán chuyên dụng, không để LLM tự tính.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolResult:
    content: Any
    # Nguồn để dựng citation: {"document_chunk_id": ...} hoặc {"external_query_record_id": ...}
    sources: list[dict[str, Any]] = field(default_factory=list)
    is_error: bool = False


class BaseTool(ABC):
    name: str
    description: str
    parameters: dict[str, Any]  # JSON Schema
    read_only: bool = True

    def spec(self) -> dict[str, Any]:
        """Định nghĩa theo OpenAI tool-calling spec (truyền vào LLMGateway.chat(tools=...))."""
        return {
            "type": "function",
            "function": {"name": self.name, "description": self.description, "parameters": self.parameters},
        }

    @abstractmethod
    async def run(self, **kwargs: Any) -> ToolResult: ...
