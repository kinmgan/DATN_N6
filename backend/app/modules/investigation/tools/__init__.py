from __future__ import annotations

import uuid

from app.infrastructure.document_processing import Embedder
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.investigation.tools.calculate import CalculateTool
from app.modules.investigation.tools.list_documents import ListDocumentsTool
from app.modules.investigation.tools.query_cic import QueryCicTool
from app.modules.investigation.tools.query_t24 import QueryT24Tool
from app.modules.investigation.tools.read_handbook import ReadHandbookTool
from app.modules.investigation.tools.search_documents import SearchDocumentsTool
from app.modules.investigation.tools.search_knowledge import SearchKnowledgeTool


def build_default_tools(
    workspace_id: uuid.UUID,
    *,
    run_id: uuid.UUID | None = None,
    embedder: Embedder | None = None,
) -> list[BaseTool]:
    """Khởi tạo bộ 7 công cụ cốt lõi (Read-only) cho phiên điều tra hồ sơ vay."""
    return [
        ListDocumentsTool(workspace_id),
        SearchDocumentsTool(workspace_id, embedder=embedder),
        SearchKnowledgeTool(embedder=embedder),
        ReadHandbookTool(),
        QueryCicTool(workspace_id, run_id=run_id),
        QueryT24Tool(workspace_id, run_id=run_id),
        CalculateTool(),
    ]


__all__ = [
    "BaseTool",
    "CalculateTool",
    "ListDocumentsTool",
    "QueryCicTool",
    "QueryT24Tool",
    "ReadHandbookTool",
    "SearchDocumentsTool",
    "SearchKnowledgeTool",
    "ToolResult",
    "build_default_tools",
]
