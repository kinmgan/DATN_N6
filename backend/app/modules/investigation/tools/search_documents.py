"""Công cụ `search_documents` — Tìm kiếm văn bản/số liệu trong tài liệu hồ sơ vay hoặc quy định nội bộ.

Đảm bảo cô lập dữ liệu 100%: luôn phân giải tập `content_ids` hợp lệ của Workspace / Knowledge
trước khi truy vấn `document_chunks` (vector search qua `KnowledgeService.search` + keyword fallback).
"""

from __future__ import annotations

import math
import re
import unicodedata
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

DEFAULT_TOP_K = 8
MAX_TOP_K = 15
STRONG_VECTOR_DISTANCE_THRESHOLD = 0.42
MEDIUM_VECTOR_DISTANCE_THRESHOLD = 0.52
MAX_VECTOR_DISTANCE_THRESHOLD = 0.68
RRF_K = 60

_TOKEN_RE = re.compile(r"[0-9a-zA-ZÀ-ỹ]+")
_PAGE_NOISE_RE = re.compile(r"^[\s\-*_#|]*(trang\s*\d+|page\s*\d+|\d+|\(pdf\s*trang\s*\d+\))*[\s\-*_#|]*$", re.IGNORECASE)
_LEGAL_ARTICLE_RE = re.compile(r"(?:^|\n)\s*điều\s+\d+\.", re.IGNORECASE)
_QUERY_ARTICLE_RE = re.compile(r"điều\s+\d+", re.IGNORECASE)
_FINANCIAL_QUERY_HINTS: tuple[str, ...] = (
    "doanh thu",
    "lợi nhuận",
    "tài sản",
    "nợ phải trả",
    "nợ ngắn hạn",
    "nợ dài hạn",
    "vốn chủ sở hữu",
    "vốn điều lệ",
    "hệ số",
    "tỷ lệ",
    "tỷ trọng",
    "dư nợ",
    "tiền gửi",
    "trái phiếu",
    "cam kết",
    "tổng mức đầu tư",
)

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

# Bảng mở rộng thuật ngữ kế toán BCTC Việt Nam (Thông tư 200) -> hỗ trợ cả Vector Search và Keyword Search
_ACCOUNTING_EXPANSION_RULES: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (
        ("doanh thu", "doanh thu thuần", "lợi nhuận sau thuế", "kết quả kinh doanh"),
        (
            "doanh thu bán hàng và cung cấp dịch vụ",
            "doanh thu thuần về bán hàng",
            "báo cáo kết quả hoạt động kinh doanh",
            "lợi nhuận sau thuế thu nhập doanh nghiệp",
            "doanh thu thuan",
            "ket qua hoat dong kinh doanh",
        ),
    ),
    (
        ("trái phiếu", "trai phieu"),
        (
            "đầu tư nắm giữ đến ngày đáo hạn",
            "đầu tư tài chính ngắn hạn",
            "đầu tư tài chính dài hạn",
            "đáo hạn",
            "lãi suất",
            "trai phieu",
            "dao han",
            "dau tu nam giu",
        ),
    ),
    (
        ("tiền gửi", "tien gui", "đáo hạn", "dao han"),
        (
            "đầu tư nắm giữ đến ngày đáo hạn",
            "tiền và tương đương tiền",
            "tiền gửi có kỳ hạn",
            "lãi suất",
            "tien gui",
            "dao han",
        ),
    ),
    (
        ("vốn điều lệ", "von dieu le", "vốn góp", "von gop"),
        (
            "vốn góp của chủ sở hữu",
            "vốn chủ sở hữu",
            "cổ phần",
            "von dieu le",
            "von gop",
            "chu so huu",
        ),
    ),
    (
        ("nợ vay", "vay ngân hàng", "vay ngắn hạn", "vay dài hạn"),
        (
            "vay và nợ thuê tài chính",
            "vay ngắn hạn",
            "vay dài hạn",
            "lãi suất vay",
            "thue tai chinh",
        ),
    ),
    (
        ("phải thu", "phai thu"),
        (
            "phải thu ngắn hạn của khách hàng",
            "trả trước cho người bán",
            "dự phòng phải thu khó đòi",
            "phai thu",
        ),
    ),
    (
        ("tồn kho", "ton kho", "hàng tồn kho"),
        (
            "hàng tồn kho",
            "nguyên liệu vật liệu",
            "thành phẩm",
            "dự phòng giảm giá hàng tồn kho",
            "hang ton kho",
        ),
    ),
    (
        ("tổng tài sản", "tài sản ngắn hạn", "tài sản dài hạn", "cân đối kế toán"),
        (
            "tài sản ngắn hạn",
            "tài sản dài hạn",
            "tổng cộng tài sản",
            "bảng cân đối kế toán hợp nhất",
            "tai san ngan han",
            "tong cong tai san",
        ),
    ),
    (
        ("nợ phải trả", "nợ ngắn hạn", "nợ dài hạn", "vốn chủ sở hữu"),
        (
            "nợ phải trả",
            "nợ ngắn hạn",
            "nợ dài hạn",
            "vốn chủ sở hữu",
            "tổng cộng nguồn vốn",
            "no phai tra",
            "von chu so huu",
        ),
    ),
    (
        ("hệ số thanh toán", "thanh toán ngắn hạn", "thanh toán hiện hành", "biên lợi nhuận", "hệ số nợ"),
        (
            "các chỉ tiêu tài chính chủ yếu",
            "hệ số thanh toán ngắn hạn",
            "khả năng thanh toán",
            "chỉ tiêu về cơ cấu vốn",
            "chỉ tiêu về khả năng sinh lời",
        ),
    ),
)


def _is_noise_chunk(text: str | None) -> bool:
    """Phát hiện các chunk rác quá ngắn (chỉ chứa số trang, footer '--- *Trang X*')."""
    if not text:
        return True
    cleaned = text.strip()
    if len(cleaned) < 20:
        return True
    if _PAGE_NOISE_RE.match(cleaned):
        return True
    alnum_count = sum(1 for ch in cleaned if ch.isalnum())
    return alnum_count < 12


def _has_numeric_table_signal(text: str | None) -> bool:
    """Kiểm tra chunk có chứa bảng Markdown kèm số liệu tài chính hay không."""
    if not text:
        return False
    return ("|" in text and ("\n|" in text or "| ---" in text)) and bool(re.search(r"\d[\d.,]{3,}", text))


def _query_wants_financial_numbers(query: str) -> bool:
    q_low = (query or "").lower()
    return any(hint in q_low for hint in _FINANCIAL_QUERY_HINTS)


def _strip_accents(text: str) -> str:
    """Chuyển chuỗi tiếng Việt có dấu sang không dấu (ASCII-folding) để bắt các chunk lỗi font/OCR."""
    if not text:
        return ""
    normalized = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
    return stripped.replace("đ", "d").replace("Đ", "D")


def _expand_accounting_phrases(query: str) -> list[str]:
    """Trả về danh sách cụm thuật ngữ kế toán mở rộng tương ứng với câu truy vấn (nếu khớp)."""
    if not query:
        return []
    q_lower = query.lower()
    q_ascii = _strip_accents(q_lower)
    expansions: list[str] = []
    seen: set[str] = set()
    for triggers, expanded_terms in _ACCOUNTING_EXPANSION_RULES:
        if any(t in q_lower or _strip_accents(t) in q_ascii for t in triggers):
            for term in expanded_terms:
                if term not in seen and term not in q_lower:
                    seen.add(term)
                    expansions.append(term)
    return expansions


def _expand_query_for_embedding(query: str) -> str:
    """Mở rộng câu truy vấn với thuật ngữ kế toán chuẩn Thông tư 200 trước khi đưa vào Vector Embedding."""
    clean_q = query.strip()
    if not clean_q:
        return clean_q
    # Chỉ lấy các cụm từ có dấu tiếng Việt chuẩn để không làm nhiễu vector ngữ nghĩa
    acc_phrases = [p for p in _expand_accounting_phrases(clean_q) if _strip_accents(p) != p]
    if not acc_phrases:
        return clean_q
    return f"{clean_q} ({', '.join(acc_phrases[:4])})"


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


def _chunk_matches_query_keywords(chunk_text: str, query: str, keywords: list[str]) -> bool:
    """Kiểm tra nhanh xem chunk có chứa cụm từ truy vấn hoặc các từ khóa chính (có dấu / không dấu) không."""
    if not chunk_text:
        return False
    text_lower = chunk_text.lower()
    text_ascii = _strip_accents(text_lower)
    q_lower = query.strip().lower()
    q_ascii = _strip_accents(q_lower)

    if q_lower and (q_lower in text_lower or (len(q_ascii) >= 4 and q_ascii in text_ascii)):
        return True

    if not keywords:
        return False

    matched_count = 0
    for kw in keywords:
        kw_ascii = _strip_accents(kw)
        if kw in text_lower or (len(kw_ascii) >= 3 and kw_ascii in text_ascii):
            matched_count += 1

    required = 1 if len(keywords) == 1 else min(2, len(keywords))
    return matched_count >= required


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
                    "Câu truy vấn hoặc cụm từ khóa cần tìm. Khi tìm khoản mục chi tiết trên BCTC, "
                    "nên ghi kèm thuật ngữ kế toán chuẩn Thông tư 200 và thuyết minh "
                    "(ví dụ: 'trái phiếu đầu tư nắm giữ đến ngày đáo hạn lãi suất', "
                    "'vốn góp của chủ sở hữu vốn điều lệ', 'vay và nợ thuê tài chính ngắn hạn')."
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

            # Bước 2: True Hybrid Search (Vector Search với Query Expansion + Keyword/ASCII Rescue -> RRF)
            candidate_k = min(max(top_k * 3, 24), 40)
            vector_query = _expand_query_for_embedding(query)
            vector_hits: list[ChunkHit] = []
            try:
                ks = KnowledgeService(session, embedder=self._embedder)
                raw_vector_hits = await ks.search(vector_query, content_ids=valid_content_ids, top_k=candidate_k)
                vector_hits = [
                    h
                    for h in raw_vector_hits
                    if (h.distance is None or h.distance <= MAX_VECTOR_DISTANCE_THRESHOLD)
                    and not _is_noise_chunk(h.chunk.chunk_text)
                ]
            except Exception:
                # Nếu dịch vụ embedding gặp sự cố tạm thời, chuyển sang tìm kiếm ILIKE bên dưới
                vector_hits = []

            # Luôn chạy Keyword Search trên toàn bộ tập tài liệu hợp lệ (không loại bỏ vector_hits)
            # để chunk khớp cả ngữ nghĩa lẫn từ khóa được cộng điểm kép trong Reciprocal Rank Fusion (RRF).
            kw_chunks: list[DocumentChunk] = []
            try:
                raw_kw_chunks = await self._keyword_fallback_search(
                    session,
                    query=query,
                    content_ids=valid_content_ids,
                    exclude_chunk_ids=set(),
                    limit=candidate_k,
                )
                kw_chunks = [ch for ch in raw_kw_chunks if not _is_noise_chunk(ch.chunk_text)]
            except Exception:
                kw_chunks = []

            hits = self._merge_hybrid_hits(
                vector_hits=vector_hits,
                keyword_chunks=kw_chunks,
                query=query,
                top_k=top_k,
                content_meta_map=content_meta_map,
            )

            # Bước 2b: Neighbor-chunk expansion cho bảng biểu / điều khoản pháp lý bị cắt qua 2 chunk liền kề
            try:
                hits = await self._expand_neighbor_chunks(
                    session,
                    hits=hits,
                    top_k=top_k,
                )
            except Exception:
                pass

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

    @staticmethod
    def _merge_hybrid_hits(
        *,
        vector_hits: list[ChunkHit],
        keyword_chunks: list[DocumentChunk],
        query: str,
        top_k: int,
        content_meta_map: dict[uuid.UUID, DocumentMeta] | None = None,
    ) -> list[ChunkHit]:
        """Hợp nhất kết quả Vector Search và Keyword Search bằng Reciprocal Rank Fusion (RRF):
        - Chunk xuất hiện ở cả Vector Search và Keyword Search được cộng dồn điểm RRF kép.
        - Vector hit có distance thấp (`<= 0.42`) có trọng số cao nhất; vector hit yếu (`> 0.52`
          không chứa từ khóa) bị giảm trọng số để Keyword Rescue (kể cả không dấu ASCII) có thể cứu.
        - Cộng thêm tín hiệu nhẹ cho tên tài liệu (`doc_title`) khớp truy vấn và bảng số liệu Markdown
          khi câu truy vấn hỏi chỉ tiêu tài chính.
        """
        if not vector_hits and not keyword_chunks:
            return []
        if not vector_hits:
            return [ChunkHit(chunk=ch, distance=0.0) for ch in keyword_chunks[:top_k]]

        keywords = _extract_search_keywords(query)
        wants_numbers = _query_wants_financial_numbers(query)

        scores: dict[uuid.UUID, float] = {}
        hit_by_id: dict[uuid.UUID, ChunkHit] = {}

        # 1. Điểm RRF từ Vector Search
        for rank, vh in enumerate(vector_hits, start=1):
            cid = vh.chunk.chunk_id
            dist = vh.distance if vh.distance is not None else 1.0
            if dist > MAX_VECTOR_DISTANCE_THRESHOLD:
                continue
            has_kw = _chunk_matches_query_keywords(vh.chunk.chunk_text or "", query, keywords)
            if dist <= STRONG_VECTOR_DISTANCE_THRESHOLD:
                w_vec = 1.45 if has_kw else 1.35
            elif dist <= MEDIUM_VECTOR_DISTANCE_THRESHOLD:
                w_vec = 1.15 if has_kw else 1.0
            else:
                w_vec = 0.85 if has_kw else 0.45
            scores[cid] = scores.get(cid, 0.0) + w_vec / (RRF_K + rank)
            if cid not in hit_by_id:
                hit_by_id[cid] = vh

        # 2. Điểm RRF từ Keyword / Accounting Phrase Search
        for rank, ch in enumerate(keyword_chunks, start=1):
            cid = ch.chunk_id
            has_kw = _chunk_matches_query_keywords(ch.chunk_text or "", query, keywords)
            w_kw = 1.25 if has_kw else 0.75
            scores[cid] = scores.get(cid, 0.0) + w_kw / (RRF_K + rank)
            if cid not in hit_by_id:
                hit_by_id[cid] = ChunkHit(chunk=ch, distance=0.0)

        # 3. Tín hiệu phụ: khớp tiêu đề tài liệu (doc_title), bảng số liệu tài chính, & tiêu đề Điều luật
        if keywords:
            kw_ascii_set = {_strip_accents(kw) for kw in keywords if len(_strip_accents(kw)) >= 3}
        else:
            kw_ascii_set = set()
        query_articles = [m.lower() for m in _QUERY_ARTICLE_RE.findall(query or "")]

        for cid, hit in hit_by_id.items():
            bonus = 0.0
            text = hit.chunk.chunk_text or ""
            if wants_numbers and _has_numeric_table_signal(text):
                bonus += 0.0045
            if query_articles:
                text_low = text.lower()
                for art in query_articles:
                    if re.search(rf"(?:^|\n)\s*{re.escape(art)}\.", text_low):
                        bonus += 0.015
                        break
                    if art in text_low:
                        bonus += 0.004
                        break
            if content_meta_map and kw_ascii_set:
                meta = content_meta_map.get(hit.chunk.content_id)
                if meta is not None and meta.doc_title:
                    title_ascii = _strip_accents(meta.doc_title.lower())
                    title_hits = sum(1 for kw in kw_ascii_set if kw in title_ascii)
                    if title_hits > 0:
                        bonus += 0.003 * min(1.0, title_hits / max(1, min(len(kw_ascii_set), 4)))
            if bonus > 0.0:
                scores[cid] = scores.get(cid, 0.0) + bonus

        ranked_ids = sorted(
            scores.keys(),
            key=lambda cid: (
                -scores[cid],
                hit_by_id[cid].distance if hit_by_id[cid].distance is not None else 1.0,
            ),
        )
        return [hit_by_id[cid] for cid in ranked_ids[:top_k]]

    async def _resolve_content_meta_map(
        self,
        session: AsyncSession,
        *,
        scope: str,
        doc_id: uuid.UUID | None,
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

        # 1. Ưu tiên khớp nguyên cụm từ truy vấn (cả có dấu và không dấu ASCII-folding)
        q_clean = query.strip()
        q_ascii = _strip_accents(q_clean)
        exact_clauses = [DocumentChunk.chunk_text.ilike(f"%{q_clean}%")]
        if q_ascii and q_ascii.lower() != q_clean.lower() and len(q_ascii) >= 4:
            exact_clauses.append(DocumentChunk.chunk_text.ilike(f"%{q_ascii}%"))

        stmt = (
            select(DocumentChunk)
            .where(
                DocumentChunk.content_id.in_(content_ids),
                or_(*exact_clauses),
            )
            .order_by(DocumentChunk.page_number.asc().nulls_last(), DocumentChunk.paragraph_index.asc().nulls_last())
            .limit(limit)
        )
        if exclude_chunk_ids:
            stmt = stmt.where(DocumentChunk.chunk_id.not_in(list(exclude_chunk_ids)))

        exact_matches = list((await session.scalars(stmt)).all())
        if len(exact_matches) >= limit:
            return exact_matches[:limit]

        # 2. Smart Keyword Fallback: Tách từ khóa + biến thể không dấu + thuật ngữ kế toán mở rộng
        keywords = _extract_search_keywords(query)
        if not keywords:
            return exact_matches

        accounting_phrases = _expand_accounting_phrases(query)
        search_terms: list[str] = []
        seen_terms: set[str] = set()
        for term in [
            *keywords,
            *[_strip_accents(kw) for kw in keywords if len(_strip_accents(kw)) >= 3],
            *accounting_phrases,
        ]:
            t_low = term.strip().lower()
            if t_low and t_low not in seen_terms:
                seen_terms.add(t_low)
                search_terms.append(t_low)

        excluded = set(exclude_chunk_ids) | {ch.chunk_id for ch in exact_matches}
        kw_stmt = select(DocumentChunk).where(
            DocumentChunk.content_id.in_(content_ids),
            or_(*[DocumentChunk.chunk_text.ilike(f"%{term}%") for term in search_terms]),
        )
        if excluded:
            kw_stmt = kw_stmt.where(DocumentChunk.chunk_id.not_in(list(excluded)))

        candidates = list((await session.scalars(kw_stmt)).all())
        if not candidates:
            return exact_matches

        bigrams = [f"{keywords[i]} {keywords[i + 1]}" for i in range(len(keywords) - 1)]
        ascii_keywords = [_strip_accents(kw) for kw in keywords]
        ascii_bigrams = [f"{ascii_keywords[i]} {ascii_keywords[i + 1]}" for i in range(len(ascii_keywords) - 1)]

        # Tính trọng số IDF trên tập ứng viên để tự động giảm nhiễu các từ lặp tiêu đề
        # (như 'báo', 'cáo', 'tài', 'chính', 'hợp', 'nhất', '2025') và ưu tiên từ khóa đặc thù.
        n_docs = len(candidates)
        cand_texts: list[tuple[str, str]] = []
        kw_df = [0] * len(keywords)
        bg_df = [0] * len(bigrams)

        for ch in candidates:
            t_low = (ch.chunk_text or "").lower()
            t_asc = _strip_accents(t_low)
            cand_texts.append((t_low, t_asc))
            for i, (kw, kw_asc) in enumerate(zip(keywords, ascii_keywords, strict=False)):
                if kw in t_low or (len(kw_asc) >= 3 and kw_asc in t_asc):
                    kw_df[i] += 1
            for i, (bg, bg_asc) in enumerate(zip(bigrams, ascii_bigrams, strict=False)):
                if bg in t_low or (len(bg_asc) >= 5 and bg_asc in t_asc):
                    bg_df[i] += 1

        kw_idf = [math.log((n_docs + 1.0) / (df + 1.0)) + 1.0 for df in kw_df]
        bg_idf = [math.log((n_docs + 1.0) / (df + 1.0)) + 1.0 for df in bg_df]

        scored_candidates: list[tuple[tuple[float, float, int, int, int], DocumentChunk]] = []
        for ch, (text_lower, text_ascii) in zip(candidates, cand_texts, strict=True):
            kw_score = sum(
                idf
                for kw, kw_asc, idf in zip(keywords, ascii_keywords, kw_idf, strict=False)
                if kw in text_lower or (len(kw_asc) >= 3 and kw_asc in text_ascii)
            )
            bigram_score = sum(
                idf
                for bg, bg_asc, idf in zip(bigrams, ascii_bigrams, bg_idf, strict=False)
                if bg in text_lower or (len(bg_asc) >= 5 and bg_asc in text_ascii)
            )
            acc_score = sum(
                1
                for phrase in accounting_phrases
                if phrase in text_lower or _strip_accents(phrase) in text_ascii
            )
            total_lex = kw_score + 1.8 * bigram_score + 2.0 * acc_score
            page_num = ch.page_number if ch.page_number is not None else 10**9
            para_idx = ch.paragraph_index if ch.paragraph_index is not None else 10**9
            scored_candidates.append(((-round(total_lex, 6), -round(bigram_score, 6), -acc_score, page_num, para_idx), ch))

        scored_candidates.sort(key=lambda item: item[0])
        remaining = limit - len(exact_matches)
        return exact_matches + [ch for _, ch in scored_candidates[:remaining]]

    @staticmethod
    async def _expand_neighbor_chunks(
        session: AsyncSession,
        *,
        hits: list[ChunkHit],
        top_k: int,
    ) -> list[ChunkHit]:
        """Nếu top-2 hit là bảng biểu số liệu hoặc điều khoản pháp lý có nguy cơ bị cắt giữa chừng,
        tự động kéo thêm 1 chunk kế tiếp cùng `content_id` (ngay sau theo `page_number, paragraph_index`)
        để bảo toàn trọn vẹn bảng KQKD / CĐKT / Điều luật trong `top_k`.
        """
        if not hits or top_k <= 2:
            return hits

        seen_ids: set[uuid.UUID] = {h.chunk.chunk_id for h in hits}
        neighbors_by_parent: dict[uuid.UUID, ChunkHit] = {}
        max_neighbors = 2

        for parent in hits[:5]:
            if len(neighbors_by_parent) >= max_neighbors:
                break
            ch = parent.chunk
            text = ch.chunk_text or ""
            is_table = _has_numeric_table_signal(text)
            is_legal = bool(_LEGAL_ARTICLE_RE.search(text))
            if not (is_table or is_legal):
                continue
            if ch.page_number is None or ch.paragraph_index is None:
                continue

            next_stmt = (
                select(DocumentChunk)
                .where(
                    DocumentChunk.content_id == ch.content_id,
                    DocumentChunk.chunk_id != ch.chunk_id,
                    or_(
                        (DocumentChunk.page_number == ch.page_number)
                        & (DocumentChunk.paragraph_index >= ch.paragraph_index),
                        DocumentChunk.page_number == ch.page_number + 1,
                    ),
                )
                .order_by(DocumentChunk.page_number.asc(), DocumentChunk.paragraph_index.asc())
                .limit(3)
            )
            nxt_rows = list((await session.scalars(next_stmt)).all())
            for nxt in nxt_rows:
                if nxt.chunk_id in seen_ids or _is_noise_chunk(nxt.chunk_text):
                    continue
                # Với bảng biểu: ưu tiên chunk nối tiếp cùng bảng (cùng paragraph_index hoặc cùng trang có bảng)
                if is_table and not _has_numeric_table_signal(nxt.chunk_text):
                    continue
                neighbors_by_parent[ch.chunk_id] = ChunkHit(
                    chunk=nxt,
                    distance=parent.distance,
                )
                seen_ids.add(nxt.chunk_id)
                break

        if not neighbors_by_parent:
            return hits

        expanded: list[ChunkHit] = []
        for hit in hits:
            expanded.append(hit)
            nb = neighbors_by_parent.get(hit.chunk.chunk_id)
            if nb is not None:
                expanded.append(nb)
            if len(expanded) >= top_k:
                break
        return expanded[:top_k]
