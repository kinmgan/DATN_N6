"""Công cụ `search_knowledge` — Tra cứu quy định pháp luật, chính sách tín dụng nội bộ và kho tri thức (`knowledge`).

Chỉ truy vấn các phiên bản tài liệu (`KnowledgeDocumentVersion`) đang còn hiệu lực trong Kho tri thức.
Không dùng để tra cứu số liệu BCTC hay hồ sơ riêng của doanh nghiệp (hãy dùng `search_documents`).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import session_scope
from app.infrastructure.document_processing import Embedder
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.investigation.tools.hybrid_search import (
    DEFAULT_TOP_K,
    MAX_TOP_K,
    execute_hybrid_search,
    resolve_knowledge_content_meta_map,
)

SessionScopeFactory = Callable[[], AbstractAsyncContextManager[AsyncSession]]


class SearchKnowledgeTool(BaseTool):
    """Tra cứu văn bản pháp luật, thông tư NHNN, chính sách tín dụng nội bộ và playbook thẩm định."""

    name = "search_knowledge"
    description = (
        "Tra cứu QUY ĐỊNH PHÁP LUẬT, THÔNG TƯ NHNN, CHÍNH SÁCH TÍN DỤNG NỘI BỘ, HẠN MỨC LTV, "
        "ĐIỀU KIỆN CẤP TÍN DỤNG và PLAYBOOK THẨM ĐỊNH đang còn hiệu lực trong Kho tri thức (Knowledge Base). "
        "KHÔNG dùng công cụ này để tìm số liệu BCTC hay thông tin riêng của doanh nghiệp vay "
        "(hãy dùng `search_documents`). "
        "Mỗi truy vấn một chủ đề, nêu rõ loại tài sản hoặc loại khoản vay. "
        "Trả về nguyên văn điều khoản/đoạn trích kèm `chunk_id`, `doc_id`, `doc_title`, `page_number`."
    )
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": (
                    "Câu truy vấn hoặc từ khóa quy định, điều khoản cần tra cứu "
                    "(ví dụ: 'Điều 5 điều kiện cấp tín dụng', 'trần LTV tài sản bảo đảm bất động sản', "
                    "'Thông tư 39 nhu cầu vốn không được cho vay', 'phân loại nợ Thông tư 31')."
                ),
            },
            "doc_id": {
                "type": "string",
                "description": (
                    "UUID của một văn bản quy định cụ thể trong Kho tri thức cần lọc "
                    "(lấy từ danh sách `knowledge_documents` của `list_documents`)."
                ),
            },
            "category": {
                "type": "string",
                "description": (
                    "Tùy chọn lọc theo tên hoặc từ khóa danh mục văn bản trong Kho tri thức "
                    "(ví dụ: 'Pháp luật', 'Chính sách nội bộ', 'Playbook')."
                ),
            },
            "top_k": {
                "type": "integer",
                "default": DEFAULT_TOP_K,
                "minimum": 1,
                "maximum": MAX_TOP_K,
                "description": f"Số lượng đoạn trích tối đa cần lấy (mặc định {DEFAULT_TOP_K}, tối đa {MAX_TOP_K}).",
            },
        },
        "required": ["query"],
        "additionalProperties": False,
    }
    read_only = True

    def __init__(
        self,
        *,
        embedder: Embedder | None = None,
        session_factory: SessionScopeFactory | None = None,
    ) -> None:
        self._embedder = embedder
        self._session_factory: SessionScopeFactory = session_factory or session_scope

    async def run(self, **kwargs: Any) -> ToolResult:
        query = str(kwargs.get("query") or "").strip()
        if not query:
            return ToolResult(
                content={"error": "Tham số 'query' không được để trống."},
                is_error=True,
            )

        raw_doc_id = kwargs.get("doc_id")
        target_doc_id: uuid.UUID | None = None
        if raw_doc_id is not None and str(raw_doc_id).strip():
            try:
                target_doc_id = uuid.UUID(str(raw_doc_id).strip())
            except ValueError:
                return ToolResult(
                    content={"error": f"Tham số 'doc_id' không phải UUID hợp lệ: '{raw_doc_id}'."},
                    is_error=True,
                )

        raw_category = kwargs.get("category")
        category = str(raw_category).strip() if raw_category is not None and str(raw_category).strip() else None

        raw_top_k = kwargs.get("top_k", DEFAULT_TOP_K)
        try:
            top_k = max(1, min(int(raw_top_k), MAX_TOP_K))
        except (TypeError, ValueError):
            top_k = DEFAULT_TOP_K

        async with self._session_factory() as session:
            content_meta_map = await resolve_knowledge_content_meta_map(
                session,
                doc_id=target_doc_id,
                category=category,
            )

            if not content_meta_map:
                return ToolResult(
                    content={
                        "query": query,
                        "scope": "knowledge",
                        "message": "Không có văn bản quy định nào còn hiệu lực khớp bộ lọc trong Kho tri thức.",
                        "results": [],
                    },
                    sources=[],
                )

            results, sources = await execute_hybrid_search(
                session,
                query=query,
                content_meta_map=content_meta_map,
                top_k=top_k,
                embedder=self._embedder,
                enable_accounting_expansion=False,
                enable_financial_signals=False,
                enable_legal_signals=True,
            )

        return ToolResult(
            content={
                "query": query,
                "scope": "knowledge",
                "total_found": len(results),
                "results": results,
            },
            sources=sources,
        )
