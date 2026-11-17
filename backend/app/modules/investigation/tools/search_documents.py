"""Công cụ `search_documents` — Tìm kiếm văn bản/số liệu trong tài liệu hồ sơ vay hoặc quy định nội bộ.

Đảm bảo cô lập dữ liệu 100%: luôn phân giải tập `content_ids` hợp lệ của Workspace / Knowledge
trước khi truy vấn `document_chunks` (vector search qua `KnowledgeService.search` + keyword fallback).
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import session_scope
from app.infrastructure.document_processing import Embedder
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.knowledge.models import (
    DocumentChunk,
    KnowledgeCategory,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
)
from app.modules.knowledge.repositories.knowledge_repository import ChunkHit
from app.modules.knowledge.services.knowledge_service import KnowledgeService
from app.modules.workspace.models import SourceDocument

SessionScopeFactory = Callable[[], AbstractAsyncContextManager[AsyncSession]]

DEFAULT_TOP_K = 5
MAX_TOP_K = 10

_TOKEN_RE = re.compile(r"[0-9a-zA-ZÀ-ỹ]+")

_VI_STOPWORDS: frozenset[str] = frozenset(
    {
        "của",
        "trong",
        "là",
        "và",
        "các",
        "những",
        "với",
        "cho",
        "về",
        "tại",
        "theo",
        "từ",
        "đến",
        "khi",
        "này",
        "đó",
        "bao",
        "nhiêu",
        "kiểm",
        "tra",
        "biết",
        "hãy",
        "tìm",
        "xem",
        "có",
        "không",
        "được",
        "trên",
        "dưới",
        "so",
        "vào",
        "ra",
        "để",
        "một",
        "như",
        "thế",
        "nào",
    }
)


def _extract_search_keywords(query: str) -> list[str]:
    """Tách câu truy vấn thành danh sách từ khóa có nghĩa (bỏ hư từ tiếng Việt, giữ từ >= 2 ký tự hoặc số)."""
    if not query:
        return []
    raw_tokens = _TOKEN_RE.findall(query.lower())
    seen: set[str] = set()
    keywords: list[str] = []
    for tok in raw_tokens:
        if tok in _VI_STOPWORDS:
            continue
        if len(tok) >= 2 or tok.isdigit():
            if tok not in seen:
                seen.add(tok)
                keywords.append(tok)
    return keywords


@dataclass(slots=True)
class DocumentMeta:
    """Metadata tài liệu tương ứng với một `content_id`."""

    content_id: uuid.UUID
    doc_id: uuid.UUID
    doc_title: str
    document_type: str | None
    source_scope: str  # "workspace" | "knowledge"


class SearchDocumentsTool(BaseTool):
    """Tìm kiếm đoạn trích văn bản/số liệu trong tài liệu hồ sơ vay hoặc quy định nội bộ."""

    name = "search_documents"
    description = (
        "Tìm kiếm đoạn văn bản/số liệu trong tài liệu hồ sơ vay hoặc văn bản quy định nội bộ. "
        "Trả về nguyên văn đoạn trích kèm `chunk_id`, `doc_id`, `doc_title`, `page_number`."
    )
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": (
                    "Câu truy vấn hoặc từ khóa cần tìm "
                    "(ví dụ: 'vốn điều lệ', 'doanh thu thuần năm 2024', 'nợ ngắn hạn')."
                ),
            },
            "scope": {
                "type": "string",
                "enum": ["workspace", "knowledge", "all"],
                "default": "workspace",
                "description": (
                    "Phạm vi tìm kiếm: 'workspace' (hồ sơ vay của doanh nghiệp), "
                    "'knowledge' (quy định/chính sách nội bộ), hoặc 'all' (cả hai)."
                ),
            },
            "doc_id": {
                "type": "string",
                "description": "UUID của một tài liệu cụ thể cần lọc (lấy từ `list_documents`).",
            },
            "document_type": {
                "type": "string",
                "description": (
                    "Loại tài liệu cần lọc (ví dụ: 'BCTC', 'ĐKKD', 'Sao kê' - khớp trên loại hoặc tên tài liệu)."
                ),
            },
            "top_k": {
                "type": "integer",
                "default": DEFAULT_TOP_K,
                "minimum": 1,
                "maximum": MAX_TOP_K,
                "description": "Số lượng đoạn trích tối đa cần lấy (mặc định 5, tối đa 10).",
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

        scope = str(kwargs.get("scope") or "workspace").strip().lower()
        if scope not in ("workspace", "knowledge", "all"):
            return ToolResult(
                content={
                    "error": (
                        f"Tham số 'scope' không hợp lệ: '{scope}'. "
                        "Chỉ chấp nhận 'workspace', 'knowledge', hoặc 'all'."
                    )
                },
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

        doc_type_filter = str(kwargs.get("document_type") or "").strip() or None

        raw_top_k = kwargs.get("top_k", DEFAULT_TOP_K)
        try:
            top_k = max(1, min(int(raw_top_k), MAX_TOP_K))
        except (TypeError, ValueError):
            top_k = DEFAULT_TOP_K

        async with self._session_factory() as session:
            # Bước 1: Phân giải Metadata -> Tập content_ids hợp lệ (cô lập dữ liệu 100%)
            content_meta_map = await self._resolve_content_meta_map(
                session,
                scope=scope,
                doc_id=target_doc_id,
                document_type=doc_type_filter,
            )

            if not content_meta_map:
                return ToolResult(
                    content={
                        "query": query,
                        "scope": scope,
                        "message": "Không có tài liệu nào khớp bộ lọc trong hồ sơ hiện tại.",
                        "results": [],
                    },
                    sources=[],
                )

            valid_content_ids = list(content_meta_map.keys())

            # Bước 2: Tìm kiếm kết hợp (Vector Search qua KnowledgeService.search + Keyword Fallback)
            hits: list[ChunkHit] = []
            try:
                ks = KnowledgeService(session, embedder=self._embedder)
                hits = await ks.search(query, content_ids=valid_content_ids, top_k=top_k)
            except Exception:
                # Nếu dịch vụ embedding gặp sự cố tạm thời, chuyển sang tìm kiếm ILIKE bên dưới
                hits = []

            seen_chunk_ids: set[uuid.UUID] = {h.chunk.chunk_id for h in hits}

            if len(hits) < top_k:
                remaining = top_k - len(hits)
                kw_chunks = await self._keyword_fallback_search(
                    session,
                    query=query,
                    content_ids=valid_content_ids,
                    exclude_chunk_ids=seen_chunk_ids,
                    limit=remaining,
                )
                for ch in kw_chunks:
                    hits.append(ChunkHit(chunk=ch, distance=0.0))
                    seen_chunk_ids.add(ch.chunk_id)

            # Bước 3: Đóng gói kết quả & Nguồn (`sources`)
            results: list[dict[str, Any]] = []
            sources: list[dict[str, Any]] = []

            for hit in hits:
                meta = content_meta_map.get(hit.chunk.content_id)
                if meta is None:
                    continue
                item = {
                    "chunk_id": str(hit.chunk.chunk_id),
                    "content_id": str(hit.chunk.content_id),
                    "doc_id": str(meta.doc_id),
                    "doc_title": meta.doc_title,
                    "document_type": meta.document_type,
                    "source_scope": meta.source_scope,
                    "page_number": hit.chunk.page_number,
                    "quote": hit.chunk.chunk_text,
                    "distance": round(float(hit.distance), 4) if hit.distance is not None else None,
                }
                results.append(item)
                sources.append(item)

        return ToolResult(
            content={
                "query": query,
                "scope": scope,
                "total_found": len(results),
                "results": results,
            },
            sources=sources,
        )

    async def _resolve_content_meta_map(
        self,
        session: AsyncSession,
        *,
        scope: str,
        doc_id: uuid.UUID | None,
        document_type: str | None,
    ) -> dict[uuid.UUID, DocumentMeta]:
        meta_map: dict[uuid.UUID, DocumentMeta] = {}

        if scope in ("workspace", "all"):
            ws_stmt = select(
                SourceDocument.content_id,
                SourceDocument.doc_id,
                SourceDocument.doc_title,
                SourceDocument.document_type,
            ).where(
                SourceDocument.workspace_id == self.workspace_id,
                SourceDocument.content_id.is_not(None),
            )
            if doc_id is not None:
                ws_stmt = ws_stmt.where(SourceDocument.doc_id == doc_id)
            if document_type:
                pattern = f"%{document_type}%"
                ws_stmt = ws_stmt.where(
                    or_(
                        SourceDocument.document_type.ilike(pattern),
                        SourceDocument.doc_title.ilike(pattern),
                    )
                )

            ws_rows = (await session.execute(ws_stmt)).all()
            for row in ws_rows:
                if row.content_id is not None:
                    meta_map[row.content_id] = DocumentMeta(
                        content_id=row.content_id,
                        doc_id=row.doc_id,
                        doc_title=row.doc_title,
                        document_type=row.document_type,
                        source_scope="workspace",
                    )

        if scope in ("knowledge", "all"):
            current_date = func.current_date()
            kn_stmt = (
                select(
                    KnowledgeDocumentVersion.content_id,
                    KnowledgeDocumentVersion.knowledge_document_id.label("doc_id"),
                    KnowledgeDocumentVersion.title.label("doc_title"),
                    KnowledgeCategory.title.label("category_title"),
                )
                .join(
                    KnowledgeDocument,
                    KnowledgeDocumentVersion.knowledge_document_id == KnowledgeDocument.doc_id,
                )
                .join(
                    KnowledgeCategory,
                    KnowledgeDocument.knowledge_category_id
                    == KnowledgeCategory.knowledge_category_id,
                )
                .where(
                    or_(
                        KnowledgeDocumentVersion.effective_date.is_(None),
                        KnowledgeDocumentVersion.effective_date <= current_date,
                    ),
                    or_(
                        KnowledgeDocumentVersion.expiry_date.is_(None),
                        KnowledgeDocumentVersion.expiry_date >= current_date,
                    ),
                )
            )
            if doc_id is not None:
                kn_stmt = kn_stmt.where(KnowledgeDocumentVersion.knowledge_document_id == doc_id)
            if document_type:
                pattern = f"%{document_type}%"
                kn_stmt = kn_stmt.where(
                    or_(
                        KnowledgeCategory.title.ilike(pattern),
                        KnowledgeDocumentVersion.title.ilike(pattern),
                    )
                )

            kn_rows = (await session.execute(kn_stmt)).all()
            for row in kn_rows:
                if row.content_id is not None and row.content_id not in meta_map:
                    meta_map[row.content_id] = DocumentMeta(
                        content_id=row.content_id,
                        doc_id=row.doc_id,
                        doc_title=row.doc_title,
                        document_type=row.category_title,
                        source_scope="knowledge",
                    )

        return meta_map

    async def _keyword_fallback_search(
        self,
        session: AsyncSession,
        *,
        query: str,
        content_ids: list[uuid.UUID],
        exclude_chunk_ids: set[uuid.UUID],
        limit: int,
    ) -> list[DocumentChunk]:
        if not content_ids or limit <= 0:
            return []

        # 1. Ưu tiên khớp nguyên cụm từ truy vấn
        stmt = (
            select(DocumentChunk)
            .where(
                DocumentChunk.content_id.in_(content_ids),
                DocumentChunk.chunk_text.ilike(f"%{query}%"),
            )
            .order_by(DocumentChunk.page_number.asc().nulls_last(), DocumentChunk.paragraph_index.asc().nulls_last())
            .limit(limit)
        )
        if exclude_chunk_ids:
            stmt = stmt.where(DocumentChunk.chunk_id.not_in(list(exclude_chunk_ids)))

        exact_matches = list((await session.scalars(stmt)).all())
        if len(exact_matches) >= limit:
            return exact_matches[:limit]

        # 2. Smart Keyword Fallback: Tách từ khóa có nghĩa và xếp hạng theo số từ khóa khớp
        keywords = _extract_search_keywords(query)
        if not keywords:
            return exact_matches

        excluded = set(exclude_chunk_ids) | {ch.chunk_id for ch in exact_matches}
        kw_stmt = select(DocumentChunk).where(
            DocumentChunk.content_id.in_(content_ids),
            or_(*[DocumentChunk.chunk_text.ilike(f"%{kw}%") for kw in keywords]),
        )
        if excluded:
            kw_stmt = kw_stmt.where(DocumentChunk.chunk_id.not_in(list(excluded)))

        candidates = list((await session.scalars(kw_stmt)).all())
        if not candidates:
            return exact_matches

        bigrams = [f"{keywords[i]} {keywords[i + 1]}" for i in range(len(keywords) - 1)]

        def _rank_key(ch: DocumentChunk) -> tuple[int, int, int, int]:
            text_lower = (ch.chunk_text or "").lower()
            kw_score = sum(1 for kw in keywords if kw in text_lower)
            bigram_score = sum(1 for bg in bigrams if bg in text_lower)
            page_num = ch.page_number if ch.page_number is not None else 10**9
            para_idx = ch.paragraph_index if ch.paragraph_index is not None else 10**9
            return (-kw_score, -bigram_score, page_num, para_idx)

        candidates.sort(key=_rank_key)
        remaining = limit - len(exact_matches)
        return exact_matches + candidates[:remaining]
