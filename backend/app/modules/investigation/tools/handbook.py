"""Cẩm nang nghiệp vụ cho agent: mục lục và nội dung từng mục của playbook/chính sách trong Kho tri thức.

Nguồn là file Markdown gốc (`DocumentContent.raw_storage_uri`) của phiên bản mới nhất còn hiệu lực, chỉ lấy
tài liệu có `authority_level` là phương pháp (`METHODOLOGY`) hoặc chính sách nội bộ (`SYNTHETIC_POLICY`, `POLICY`).
Văn bản luật không vào cẩm nang: quá dài và không phải quy trình làm việc; vẫn tra bằng `search_knowledge`.

Mỗi mục được đánh mã `<mã tài liệu> §<số mục>` theo đề mục trong file (ví dụ `M04 §2.1`, `P02 §1.3`).
Tài liệu đã phân tích được giữ trong bộ nhớ theo `content_id` (nội dung của một `content_id` không đổi).
"""

from __future__ import annotations

import logging
import re
import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, field

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import session_scope
from app.infrastructure.storage import get_storage
from app.modules.knowledge.models import DocumentContent, KnowledgeDocumentVersion

logger = logging.getLogger(__name__)

SessionScopeFactory = Callable[[], AbstractAsyncContextManager[AsyncSession]]

HANDBOOK_AUTHORITY_LEVELS = frozenset({"METHODOLOGY", "SYNTHETIC_POLICY", "POLICY"})
# Trần độ dài một mục trả cho agent (~3.500 token); mục dài hơn thì chỉ dẫn sang các mục con
MAX_SECTION_CHARS = 9000

_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", flags=re.DOTALL)
_AUTHORITY_RE = re.compile(r"^authority_level:\s*\"?([A-Z_]+)", flags=re.MULTILINE)
_HEADING_RE = re.compile(r"^(#{2,3})\s+(.+?)\s*$")
_SECTION_NO_RE = re.compile(r"^§?\s*(\d+(?:\.\d+)*)\.?\s+(.*)$")
_DOC_CODE_RE = re.compile(r"^([A-Z]\d{2})\b")
_REF_RE = re.compile(r"([A-Z]\d{2})\s*§?\s*(\d+(?:\.\d+)*)", flags=re.IGNORECASE)
_MARKUP_RE = re.compile(r"[`*]")


@dataclass(slots=True)
class HandbookSection:
    ref: str
    level: int
    title: str
    text: str


@dataclass(slots=True)
class HandbookDocument:
    code: str
    title: str
    doc_id: uuid.UUID
    content_id: uuid.UUID
    sections: list[HandbookSection] = field(default_factory=list)


@dataclass(slots=True)
class Handbook:
    documents: list[HandbookDocument] = field(default_factory=list)

    def find(self, ref: str) -> tuple[HandbookDocument, HandbookSection] | None:
        match = _REF_RE.search(ref or "")
        if match is None:
            return None
        code, number = match.group(1).upper(), match.group(2)
        for doc in self.documents:
            if doc.code != code:
                continue
            for section in doc.sections:
                if section.ref == f"{code} §{number}":
                    return doc, section
        return None

    def render_index(self) -> str:
        """Mục lục gọn để đặt vào system prompt: mỗi mục một dòng."""
        lines: list[str] = []
        for doc in self.documents:
            lines.append(f"- {doc.title}")
            for section in doc.sections:
                indent = "  " if section.level == 2 else "    "
                lines.append(f"{indent}{section.ref} {section.title}")
        return "\n".join(lines)


_DOC_CACHE: dict[uuid.UUID, HandbookDocument | None] = {}


def _clean_title(text: str) -> str:
    cleaned = _MARKUP_RE.sub("", text).strip()
    return cleaned[:90]


def parse_handbook_document(
    markdown: str, *, title: str, doc_id: uuid.UUID, content_id: uuid.UUID
) -> HandbookDocument | None:
    """Tách file Markdown thành các mục đánh số. Trả `None` nếu không phải tài liệu cẩm nang."""
    front = _FRONTMATTER_RE.match(markdown)
    authority = _AUTHORITY_RE.search(front.group(1)) if front else None
    if authority is None or authority.group(1) not in HANDBOOK_AUTHORITY_LEVELS:
        return None
    code_match = _DOC_CODE_RE.match(title.strip())
    if code_match is None:
        return None
    code = code_match.group(1)
    body = markdown[front.end():] if front else markdown
    lines = body.splitlines()

    headings: list[tuple[int, int, str, str]] = []  # (dòng, cấp, số mục, tiêu đề)
    in_code = False
    for idx, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        heading = _HEADING_RE.match(line)
        if heading is None:
            continue
        numbered = _SECTION_NO_RE.match(heading.group(2).strip())
        if numbered is None:
            continue
        headings.append((idx, len(heading.group(1)), numbered.group(1), numbered.group(2)))

    doc = HandbookDocument(code=code, title=title.strip(), doc_id=doc_id, content_id=content_id)
    seen: set[str] = set()
    for pos, (start, level, number, heading_title) in enumerate(headings):
        end = len(lines)
        for next_start, next_level, _, _ in headings[pos + 1 :]:
            if next_level <= level:
                end = next_start
                break
        ref = f"{code} §{number}"
        if ref in seen:
            continue
        seen.add(ref)
        text = "\n".join(lines[start:end]).strip().rstrip("-").strip()
        doc.sections.append(HandbookSection(ref=ref, level=level, title=_clean_title(heading_title), text=text))
    return doc if doc.sections else None


async def load_handbook(
    *,
    session_factory: SessionScopeFactory | None = None,
    read_object: Callable[[str], object] | None = None,
) -> Handbook:
    """Nạp cẩm nang từ các phiên bản mới nhất còn hiệu lực trong Kho tri thức. Lỗi thì trả cẩm nang rỗng."""
    factory = session_factory or session_scope
    try:
        async with factory() as session:
            current = func.current_date()
            latest = (
                select(
                    KnowledgeDocumentVersion.knowledge_document_id,
                    func.max(KnowledgeDocumentVersion.version_number).label("version_number"),
                )
                .where(
                    or_(
                        KnowledgeDocumentVersion.effective_date.is_(None),
                        KnowledgeDocumentVersion.effective_date <= current,
                    ),
                    or_(
                        KnowledgeDocumentVersion.expiry_date.is_(None),
                        KnowledgeDocumentVersion.expiry_date >= current,
                    ),
                )
                .group_by(KnowledgeDocumentVersion.knowledge_document_id)
                .subquery()
            )
            stmt = (
                select(
                    KnowledgeDocumentVersion.knowledge_document_id,
                    KnowledgeDocumentVersion.title,
                    KnowledgeDocumentVersion.content_id,
                    DocumentContent.raw_storage_uri,
                )
                .join(
                    latest,
                    (latest.c.knowledge_document_id == KnowledgeDocumentVersion.knowledge_document_id)
                    & (latest.c.version_number == KnowledgeDocumentVersion.version_number),
                )
                .join(DocumentContent, DocumentContent.content_id == KnowledgeDocumentVersion.content_id)
                .where(DocumentContent.mime_type.in_(("text/markdown", "text/x-markdown")))
                .order_by(KnowledgeDocumentVersion.title)
            )
            rows = (await session.execute(stmt)).all()
    except Exception:
        logger.warning("handbook_load_failed", exc_info=True)
        return Handbook()

    reader = read_object or get_storage().get_object
    handbook = Handbook()
    for row in rows:
        if row.content_id not in _DOC_CACHE:
            try:
                raw = reader(row.raw_storage_uri)
                if hasattr(raw, "__await__"):
                    raw = await raw  # type: ignore[misc]
                markdown = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
                _DOC_CACHE[row.content_id] = parse_handbook_document(
                    markdown,
                    title=row.title,
                    doc_id=row.knowledge_document_id,
                    content_id=row.content_id,
                )
            except Exception:
                logger.warning("handbook_document_load_failed", extra={"content_id": str(row.content_id)}, exc_info=True)
                continue
        doc = _DOC_CACHE[row.content_id]
        if doc is not None:
            handbook.documents.append(doc)
    handbook.documents.sort(key=lambda d: d.code)
    return handbook


def build_handbook_index_block(handbook: Handbook) -> str | None:
    """Khối mục lục gắn vào cuối system prompt; `None` khi kho tri thức chưa có cẩm nang."""
    if not handbook.documents:
        return None
    return "\n".join(
        (
            "### [MỤC LỤC CẨM NANG NGHIỆP VỤ (đọc bằng công cụ read_handbook)]",
            "Phương pháp, quy trình, công thức và ngưỡng của Ngân hàng. Đọc đúng mục trước khi thẩm định nội dung tương ứng.",
            handbook.render_index(),
        )
    )
