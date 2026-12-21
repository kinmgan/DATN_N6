"""Công cụ `search_documents` — Tìm kiếm văn bản/số liệu trong tài liệu hồ sơ vay của doanh nghiệp (`workspace`).

Đảm bảo cô lập dữ liệu 100%: chỉ phân giải tập `content_ids` thuộc `SourceDocument` của `workspace_id`
hiện tại trước khi thực thi Hybrid Search (Vector + Accounting Query Expansion + Keyword/ASCII Rescue -> RRF).
Để tra cứu quy định nội bộ / văn bản pháp luật, sử dụng công cụ riêng `search_knowledge`.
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
    MAX_VECTOR_DISTANCE_THRESHOLD,
    MEDIUM_VECTOR_DISTANCE_THRESHOLD,
    RRF_K,
    STRONG_VECTOR_DISTANCE_THRESHOLD,
    DocumentMeta,
    _chunk_matches_query_keywords,
    _expand_accounting_phrases,
    _expand_query_for_embedding,
    _extract_search_keywords,
    _has_numeric_table_signal,
    _is_noise_chunk,
    _query_wants_financial_numbers,
    _strip_accents,
    execute_hybrid_search,
    expand_neighbor_chunks,
    keyword_fallback_search,
    merge_hybrid_hits,
    resolve_workspace_content_meta_map,
)
from app.modules.knowledge.models import DocumentChunk
from app.modules.knowledge.repositories.knowledge_repository import ChunkHit

SessionScopeFactory = Callable[[], AbstractAsyncContextManager[AsyncSession]]

__all__ = [
    "DEFAULT_TOP_K",
    "MAX_TOP_K",
    "MAX_VECTOR_DISTANCE_THRESHOLD",
    "MEDIUM_VECTOR_DISTANCE_THRESHOLD",
    "RRF_K",
    "STRONG_VECTOR_DISTANCE_THRESHOLD",
    "DocumentMeta",
    "SearchDocumentsTool",
    "_chunk_matches_query_keywords",
    "_expand_accounting_phrases",
    "_expand_query_for_embedding",
    "_extract_search_keywords",
    "_has_numeric_table_signal",
    "_is_noise_chunk",
    "_query_wants_financial_numbers",
    "_strip_accents",
]


class SearchDocumentsTool(BaseTool):
    """Tìm kiếm đoạn trích văn bản/số liệu trong tài liệu hồ sơ vay của doanh nghiệp (`workspace`)."""

    name = "search_documents"
    description = (
        "Tìm kiếm đoạn văn bản/số liệu trong TÀI LIỆU HỒ SƠ VAY của doanh nghiệp hiện tại "
        "(BCTC, Báo cáo thường niên, ĐKKD, Nghị quyết, phương án vay, hồ sơ tài sản bảo đảm...). "
        "KHÔNG dùng công cụ này để tra cứu quy định nội bộ hoặc luật/thông tư (hãy dùng `search_knowledge`). "
        "Mỗi truy vấn một chủ đề, viết ngắn bằng thuật ngữ có trong tài liệu, không chép nguyên câu hỏi. "
        "Chưa thấy thì đổi thuật ngữ, tìm ở tài liệu khác hoặc bỏ `doc_id`. "
        "Trả về nguyên văn đoạn trích kèm `chunk_id`, `doc_id`, `doc_title`, `page_number`."
    )
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": (
                    "Câu truy vấn hoặc cụm từ khóa cần tìm trong hồ sơ doanh nghiệp. Khi tìm khoản mục "
                    "chi tiết trên BCTC, nên ghi kèm thuật ngữ kế toán chuẩn Thông tư 200 và thuyết minh "
                    "(ví dụ: 'trái phiếu đầu tư nắm giữ đến ngày đáo hạn lãi suất', "
                    "'vốn góp của chủ sở hữu vốn điều lệ', 'vay và nợ thuê tài chính ngắn hạn')."
                ),
            },
            "doc_id": {
                "type": "string",
                "description": (
                    "UUID của một tài liệu hồ sơ doanh nghiệp cụ thể cần lọc "
                    "(lấy từ danh sách `workspace_documents` của `list_documents`)."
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
        workspace_id: uuid.UUID,
        *,
        embedder: Embedder | None = None,
        session_factory: SessionScopeFactory | None = None,
    ) -> None:
        self.workspace_id = workspace_id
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

        raw_top_k = kwargs.get("top_k", DEFAULT_TOP_K)
        try:
            top_k = max(1, min(int(raw_top_k), MAX_TOP_K))
        except (TypeError, ValueError):
            top_k = DEFAULT_TOP_K

        async with self._session_factory() as session:
            content_meta_map = await resolve_workspace_content_meta_map(
                session,
                workspace_id=self.workspace_id,
                doc_id=target_doc_id,
            )

            if not content_meta_map:
                return ToolResult(
                    content={
                        "query": query,
                        "scope": "workspace",
                        "message": "Không có tài liệu nào khớp bộ lọc trong hồ sơ hiện tại.",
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
                enable_accounting_expansion=True,
                enable_financial_signals=True,
                enable_legal_signals=False,
            )

        return ToolResult(
            content={
                "query": query,
                "scope": "workspace",
                "total_found": len(results),
                "results": results,
            },
            sources=sources,
        )

    @staticmethod
    def _merge_hybrid_hits(
        *,
        vector_hits: list[ChunkHit],
        keyword_chunks: list[DocumentChunk],
        query: str,
        top_k: int,
        content_meta_map: dict[uuid.UUID, DocumentMeta] | None = None,
    ) -> list[ChunkHit]:
        return merge_hybrid_hits(
            vector_hits=vector_hits,
            keyword_chunks=keyword_chunks,
            query=query,
            top_k=top_k,
            content_meta_map=content_meta_map,
            enable_financial_signals=True,
            enable_legal_signals=False,
        )

    async def _keyword_fallback_search(
        self,
        session: AsyncSession,
        *,
        query: str,
        content_ids: list[uuid.UUID],
        exclude_chunk_ids: set[uuid.UUID],
        limit: int,
    ) -> list[DocumentChunk]:
        return await keyword_fallback_search(
            session,
            query=query,
            content_ids=content_ids,
            exclude_chunk_ids=exclude_chunk_ids,
            limit=limit,
            enable_accounting_expansion=True,
        )

    @staticmethod
    async def _expand_neighbor_chunks(
        session: AsyncSession,
        *,
        hits: list[ChunkHit],
        top_k: int,
    ) -> list[ChunkHit]:
        return await expand_neighbor_chunks(
            session,
            hits=hits,
            top_k=top_k,
            expand_tables=True,
            expand_legal_articles=False,
        )
