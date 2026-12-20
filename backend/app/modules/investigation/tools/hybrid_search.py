"""Lõi tìm kiếm lai (Hybrid Search) dùng chung cho `search_documents`, `search_knowledge`, và `WorkspaceService`.

Bao gồm:
- Phân giải tập `content_ids` hợp lệ theo phạm vi (`workspace` / `knowledge` / `all`) đảm bảo cô lập dữ liệu 100%.
- Vector Search qua `KnowledgeService.search` kết hợp Accounting Query Expansion (tùy chọn cho BCTC).
- Smart Keyword & ASCII-folding Fallback + IDF scoring.
- Reciprocal Rank Fusion (RRF) với tín hiệu phụ theo miền (bảng số liệu tài chính / Điều khoản pháp lý / tiêu đề).
- Neighbor-chunk expansion bảo toàn bảng biểu hoặc điều luật bị cắt qua 2 chunk liền kề.
"""

from __future__ import annotations

import math
import re
import unicodedata
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.document_processing import Embedder
from app.modules.knowledge.models import (
    DocumentChunk,
    KnowledgeCategory,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
)
from app.modules.knowledge.repositories.knowledge_repository import ChunkHit
from app.modules.knowledge.services.knowledge_service import KnowledgeService
from app.modules.workspace.models import SourceDocument

DEFAULT_TOP_K = 8  # khớp ngưỡng Hit@8 / Recall@8 của evals (trước 2026-12-20: 5)
MAX_TOP_K = 15
STRONG_VECTOR_DISTANCE_THRESHOLD = 0.42
MEDIUM_VECTOR_DISTANCE_THRESHOLD = 0.52
MAX_VECTOR_DISTANCE_THRESHOLD = 0.68
RRF_K = 60

_TOKEN_RE = re.compile(r"[0-9a-zA-ZÀ-ỹ]+")
_PAGE_NOISE_RE = re.compile(
    r"^[\s\-*_#|]*(trang\s*\d+|page\s*\d+|\d+|\(pdf\s*trang\s*\d+\))*[\s\-*_#|]*$",
    re.IGNORECASE,
)
_LEGAL_ARTICLE_RE = re.compile(r"(?:^|\n)\s*điều\s+\d+\.", re.IGNORECASE)
# Dòng chỉ tiêu BCTC dạng chữ: mã 2-3 chữ số đầu dòng, rồi tên chỉ tiêu, rồi một số tiền có phân tách hàng nghìn
_FS_ROW_RE = re.compile(r"(?m)^\s*\d{2,3}\s+(?:[IVX]+\.|\d{1,2}\.)?\s*[^\W\d][^\n]*?\(?\d{1,3}(?:[.,]\d{3}){2,}")
_MIN_FS_ROWS = 3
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
    if ("|" in text and ("\n|" in text or "| ---" in text)) and bool(re.search(r"\d[\d.,]{3,}", text)):
        return True
    # Bảng BCTC qua OCR thành dòng chữ thường: "60 18. Lợi nhuận sau thuế TNDN 393.088.335.567 ..."
    return len(_FS_ROW_RE.findall(text)) >= _MIN_FS_ROWS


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


async def resolve_workspace_content_meta_map(
    session: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    doc_id: uuid.UUID | None = None,
) -> dict[uuid.UUID, DocumentMeta]:
    """Phân giải tập `content_id -> DocumentMeta` thuộc riêng hồ sơ vay (`workspace_id`)."""
    meta_map: dict[uuid.UUID, DocumentMeta] = {}
    ws_stmt = select(
        SourceDocument.content_id,
        SourceDocument.doc_id,
        SourceDocument.doc_title,
        SourceDocument.document_type,
    ).where(
        SourceDocument.workspace_id == workspace_id,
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
    return meta_map


async def resolve_knowledge_content_meta_map(
    session: AsyncSession,
    *,
    doc_id: uuid.UUID | None = None,
    category: str | None = None,
) -> dict[uuid.UUID, DocumentMeta]:
    """Phân giải tập `content_id -> DocumentMeta` thuộc Kho tri thức (`knowledge`).

    Chỉ lấy phiên bản mới nhất (`max(version_number)`) của mỗi tài liệu đang còn hiệu lực;
    các phiên bản cũ vẫn giữ nguyên trong DB để phục vụ audit và trích dẫn lịch sử.
    """
    meta_map: dict[uuid.UUID, DocumentMeta] = {}
    current_date = func.current_date()
    latest_sub = (
        select(
            KnowledgeDocumentVersion.knowledge_document_id.label("doc_id"),
            func.max(KnowledgeDocumentVersion.version_number).label("max_ver"),
        )
        .group_by(KnowledgeDocumentVersion.knowledge_document_id)
        .subquery()
    )
    kn_stmt = (
        select(
            KnowledgeDocumentVersion.content_id,
            KnowledgeDocumentVersion.knowledge_document_id.label("doc_id"),
            KnowledgeDocumentVersion.title.label("doc_title"),
            KnowledgeCategory.title.label("category_title"),
        )
        .join(
            latest_sub,
            (KnowledgeDocumentVersion.knowledge_document_id == latest_sub.c.doc_id)
            & (KnowledgeDocumentVersion.version_number == latest_sub.c.max_ver),
        )
        .join(
            KnowledgeDocument,
            KnowledgeDocumentVersion.knowledge_document_id == KnowledgeDocument.doc_id,
        )
        .join(
            KnowledgeCategory,
            KnowledgeDocument.knowledge_category_id == KnowledgeCategory.knowledge_category_id,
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
    if category is not None and category.strip():
        kn_stmt = kn_stmt.where(KnowledgeCategory.title.ilike(f"%{category.strip()}%"))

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


async def resolve_content_meta_map(
    session: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    scope: str = "all",
    doc_id: uuid.UUID | None = None,
    category: str | None = None,
) -> dict[uuid.UUID, DocumentMeta]:
    """Phân giải metadata tổng hợp theo `scope` ('workspace' | 'knowledge' | 'all').

    Dùng cho `WorkspaceService` nơi API tìm kiếm phía UI hỗ trợ lọc linh hoạt cả 3 phạm vi.
    """
    meta_map: dict[uuid.UUID, DocumentMeta] = {}

    if scope in ("workspace", "all"):
        ws_map = await resolve_workspace_content_meta_map(
            session,
            workspace_id=workspace_id,
            doc_id=doc_id,
        )
        meta_map.update(ws_map)

    if scope in ("knowledge", "all"):
        kn_map = await resolve_knowledge_content_meta_map(
            session,
            doc_id=doc_id,
            category=category,
        )
        for cid, meta in kn_map.items():
            if cid not in meta_map:
                meta_map[cid] = meta

    return meta_map


async def keyword_fallback_search(
    session: AsyncSession,
    *,
    query: str,
    content_ids: list[uuid.UUID],
    exclude_chunk_ids: set[uuid.UUID],
    limit: int,
    enable_accounting_expansion: bool = True,
) -> list[DocumentChunk]:
    """Tìm kiếm từ khóa kết hợp khớp cụm nguyên văn, ASCII-folding, IDF và mở rộng thuật ngữ kế toán (tùy chọn)."""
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
            DocumentChunk.is_current(),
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

    # 2. Smart Keyword Fallback: Tách từ khóa + biến thể không dấu + thuật ngữ kế toán mở rộng (nếu bật)
    keywords = _extract_search_keywords(query)
    if not keywords:
        return exact_matches

    accounting_phrases = _expand_accounting_phrases(query) if enable_accounting_expansion else []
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
        DocumentChunk.is_current(),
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
        scored_candidates.append(
            ((-round(total_lex, 6), -round(bigram_score, 6), -acc_score, page_num, para_idx), ch)
        )

    scored_candidates.sort(key=lambda item: item[0])
    remaining = limit - len(exact_matches)
    return exact_matches + [ch for _, ch in scored_candidates[:remaining]]


def merge_hybrid_hits(
    *,
    vector_hits: list[ChunkHit],
    keyword_chunks: list[DocumentChunk],
    query: str,
    top_k: int,
    content_meta_map: dict[uuid.UUID, DocumentMeta] | None = None,
    enable_financial_signals: bool = True,
    enable_legal_signals: bool = True,
) -> list[ChunkHit]:
    """Hợp nhất kết quả Vector Search và Keyword Search bằng Reciprocal Rank Fusion (RRF):
    - Chunk xuất hiện ở cả Vector Search và Keyword Search được cộng dồn điểm RRF kép.
    - Vector hit có distance thấp (`<= 0.42`) có trọng số cao nhất; vector hit yếu (`> 0.52`
      không chứa từ khóa) bị giảm trọng số để Keyword Rescue (kể cả không dấu ASCII) có thể cứu.
    - Cộng thêm tín hiệu phụ phù hợp miền: bảng số liệu Markdown (khi tìm tài liệu tài chính),
      tiêu đề Điều luật (`Điều X.`, khi tìm quy định/KB), và tên tài liệu (`doc_title`).
    """
    if not vector_hits and not keyword_chunks:
        return []
    if not vector_hits:
        return [ChunkHit(chunk=ch, distance=0.0) for ch in keyword_chunks[:top_k]]

    keywords = _extract_search_keywords(query)
    wants_numbers = enable_financial_signals and _query_wants_financial_numbers(query)

    scores: dict[uuid.UUID, float] = {}
    hit_by_id: dict[uuid.UUID, ChunkHit] = {}

    # 1. Điểm RRF từ Vector Search
    seen_vec_ids: set[uuid.UUID] = set()
    for rank, vh in enumerate(vector_hits, start=1):
        cid = vh.chunk.chunk_id
        if cid in seen_vec_ids:
            continue
        seen_vec_ids.add(cid)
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

    # 2. Điểm RRF từ Keyword / Phrase Search
    seen_kw_ids: set[uuid.UUID] = set()
    for rank, ch in enumerate(keyword_chunks, start=1):
        cid = ch.chunk_id
        if cid in seen_kw_ids:
            continue
        seen_kw_ids.add(cid)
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
    query_articles = [m.lower() for m in _QUERY_ARTICLE_RE.findall(query or "")] if enable_legal_signals else []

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


async def expand_neighbor_chunks(
    session: AsyncSession,
    *,
    hits: list[ChunkHit],
    top_k: int,
    expand_tables: bool = True,
    expand_legal_articles: bool = True,
) -> list[ChunkHit]:
    """Nếu hit hàng đầu là bảng biểu số liệu hoặc điều khoản pháp lý có nguy cơ bị cắt giữa chừng,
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
        is_table = expand_tables and _has_numeric_table_signal(text)
        is_legal = expand_legal_articles and bool(_LEGAL_ARTICLE_RE.search(text))
        if not (is_table or is_legal):
            continue
        if ch.page_number is None or ch.paragraph_index is None:
            continue

        next_stmt = (
            select(DocumentChunk)
            .where(
                DocumentChunk.content_id == ch.content_id,
                DocumentChunk.chunk_id != ch.chunk_id,
                DocumentChunk.is_current(),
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

    # Đoạn kéo thêm được CỘNG vào (tối đa `max_neighbors`), không đẩy kết quả xếp hạng khác ra khỏi top_k
    expanded: list[ChunkHit] = []
    for hit in hits[:top_k]:
        expanded.append(hit)
        nb = neighbors_by_parent.get(hit.chunk.chunk_id)
        if nb is not None:
            expanded.append(nb)
    return expanded[: top_k + max_neighbors]


async def execute_hybrid_search(
    session: AsyncSession,
    *,
    query: str,
    content_meta_map: dict[uuid.UUID, DocumentMeta],
    top_k: int,
    embedder: Embedder | None = None,
    enable_accounting_expansion: bool = True,
    enable_financial_signals: bool = True,
    enable_legal_signals: bool = True,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Thực thi trọn vẹn pipeline Hybrid Search (Vector + Keyword -> RRF -> Neighbor Expansion)
    và đóng gói `(results, sources)` chuẩn cho `ToolResult`.
    """
    valid_content_ids = list(content_meta_map.keys())
    candidate_k = min(max(top_k * 3, 24), 40)
    vector_query = _expand_query_for_embedding(query) if enable_accounting_expansion else query.strip()

    vector_hits: list[ChunkHit] = []
    try:
        ks = KnowledgeService(session, embedder=embedder)
        raw_vector_hits = await ks.search(vector_query, content_ids=valid_content_ids, top_k=candidate_k)
        vector_hits = [
            h
            for h in raw_vector_hits
            if (h.distance is None or h.distance <= MAX_VECTOR_DISTANCE_THRESHOLD)
            and not _is_noise_chunk(h.chunk.chunk_text)
        ]
    except Exception:
        vector_hits = []

    kw_chunks: list[DocumentChunk] = []
    try:
        raw_kw_chunks = await keyword_fallback_search(
            session,
            query=query,
            content_ids=valid_content_ids,
            exclude_chunk_ids=set(),
            limit=candidate_k,
            enable_accounting_expansion=enable_accounting_expansion,
        )
        kw_chunks = [ch for ch in raw_kw_chunks if not _is_noise_chunk(ch.chunk_text)]
    except Exception:
        kw_chunks = []

    hits = merge_hybrid_hits(
        vector_hits=vector_hits,
        keyword_chunks=kw_chunks,
        query=query,
        top_k=top_k,
        content_meta_map=content_meta_map,
        enable_financial_signals=enable_financial_signals,
        enable_legal_signals=enable_legal_signals,
    )

    try:
        hits = await expand_neighbor_chunks(
            session,
            hits=hits,
            top_k=top_k,
            expand_tables=enable_financial_signals,
            expand_legal_articles=enable_legal_signals,
        )
    except Exception:
        pass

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

    return results, sources
