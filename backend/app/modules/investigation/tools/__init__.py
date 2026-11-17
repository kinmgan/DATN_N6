from __future__ import annotations

import uuid

from app.infrastructure.document_processing import Embedder
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.investigation.tools.calculate import CalculateTool
from app.modules.investigation.tools.list_documents import ListDocumentsTool
from app.modules.investigation.tools.search_documents import SearchDocumentsTool


def build_default_tools(
    workspace_id: uuid.UUID,
    *,
    embedder: Embedder | None = None,
) -> list[BaseTool]:
    """Khởi tạo bộ 3 công cụ cốt lõi (Read-only) cho phiên điều tra hồ sơ vay."""
    return [
        ListDocumentsTool(workspace_id),
        SearchDocumentsTool(workspace_id, embedder=embedder),
        CalculateTool(),
    ]


__all__ = [
    "BaseTool",
    "CalculateTool",
    "ListDocumentsTool",
    "SearchDocumentsTool",
    "ToolResult",
    "build_default_tools",
]
