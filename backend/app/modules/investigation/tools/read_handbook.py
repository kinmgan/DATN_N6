"""Công cụ `read_handbook` — Đọc nguyên văn một mục của cẩm nang nghiệp vụ (playbook, chính sách nội bộ).

Khác `search_knowledge` (trả vài đoạn rời theo độ giống), công cụ này trả trọn một mục theo mã trong mục lục
(ví dụ `M04 §2.1`) để agent làm theo đúng các bước. Các chunk thuộc mục được nạp làm nguồn nên trích dẫn được.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import session_scope
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.investigation.tools.handbook import (
    MAX_SECTION_CHARS,
    Handbook,
    HandbookDocument,
    HandbookSection,
    load_handbook,
)
from app.modules.knowledge.models import DocumentChunk

SessionScopeFactory = Callable[[], AbstractAsyncContextManager[AsyncSession]]
HandbookLoader = Callable[[], Any]

_WS_RE = re.compile(r"\s+")
# Số ký tự đầu của chunk dùng để nhận ra chunk nằm trong mục
_CHUNK_PROBE_CHARS = 60


def _squash(text: str) -> str:
    return _WS_RE.sub(" ", text).strip()


def _sub_sections(doc: HandbookDocument, section: HandbookSection) -> list[str]:
    prefix = section.ref + "."
    return [s.ref for s in doc.sections if s.ref.startswith(prefix)]


class ReadHandbookTool(BaseTool):
    """Đọc trọn một mục cẩm nang theo mã trong mục lục."""

    name = "read_handbook"
    description = (
        "Đọc NGUYÊN VĂN một mục của CẨM NANG NGHIỆP VỤ (playbook phương pháp thẩm định, chính sách tín dụng/"
        "tài sản bảo đảm nội bộ) theo mã trong [MỤC LỤC CẨM NANG NGHIỆP VỤ], ví dụ 'M04 §2.1', 'P02 §1.3'. "
        "Dùng để biết CÁCH thẩm định: các bước, công thức, số liệu đầu vào cần có, ngưỡng và mã quy tắc. "
        "Có thể gọi nhiều mục cùng lượt. Trả kèm `citable_chunks` (chunk_id) để trích dẫn ngưỡng/quy tắc."
    )
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "section": {
                "type": "string",
                "description": "Mã mục trong mục lục cẩm nang, dạng '<mã tài liệu> §<số mục>', ví dụ 'M04 §2.1'.",
            }
        },
        "required": ["section"],
        "additionalProperties": False,
    }
    read_only = True

    def __init__(
        self,
        *,
        loader: HandbookLoader | None = None,
        session_factory: SessionScopeFactory | None = None,
    ) -> None:
        self._loader = loader or load_handbook
        self._session_factory: SessionScopeFactory = session_factory or session_scope

    async def run(self, **kwargs: Any) -> ToolResult:
        ref = str(kwargs.get("section") or "").strip()
        if not ref:
            return ToolResult(content={"error": "Tham số 'section' không được để trống."}, is_error=True)

        handbook: Handbook = await self._loader()
        found = handbook.find(ref)
        if found is None:
            codes = ", ".join(d.code for d in handbook.documents) or "(trống)"
            return ToolResult(
                content={
                    "error": (
                        f"Không có mục '{ref}' trong cẩm nang. Dùng đúng mã trong mục lục "
                        f"(tài liệu hiện có: {codes}), ví dụ 'M04 §2.1'."
                    )
                },
                is_error=True,
            )
        doc, section = found

        text = section.text
        truncated = len(text) > MAX_SECTION_CHARS
        if truncated:
            text = text[:MAX_SECTION_CHARS]

        sources = await self._section_chunks(doc, text)
        content: dict[str, Any] = {
            "section": section.ref,
            "title": section.title,
            "doc_title": doc.title,
            "text": text,
            "citable_chunks": [
                {"chunk_id": src["chunk_id"], "begins": _squash(src["quote"])[:_CHUNK_PROBE_CHARS]}
                for src in sources
            ],
        }
        if truncated:
            content["note"] = (
                "Mục quá dài nên bị cắt. Đọc tiếp các mục con: " + ", ".join(_sub_sections(doc, section))
            )
        return ToolResult(content=content, sources=sources)

    async def _section_chunks(self, doc: HandbookDocument, section_text: str) -> list[dict[str, Any]]:
        """Chunk của tài liệu có đoạn đầu nằm trong mục -> nguồn trích dẫn được (lỗi thì bỏ qua)."""
        haystack = _squash(section_text)
        try:
            async with self._session_factory() as session:
                stmt = select(DocumentChunk).where(
                    DocumentChunk.content_id == doc.content_id,
                    DocumentChunk.superseded_at.is_(None),
                )
                chunks = list((await session.scalars(stmt)).all())
        except Exception:
            return []

        sources: list[dict[str, Any]] = []
        for chunk in chunks:
            probe = _squash(chunk.chunk_text or "")[:_CHUNK_PROBE_CHARS]
            if len(probe) < 20 or probe not in haystack:
                continue
            sources.append(
                {
                    "chunk_id": str(chunk.chunk_id),
                    "content_id": str(chunk.content_id),
                    "doc_id": str(doc.doc_id),
                    "doc_title": doc.title,
                    "document_type": "Cẩm nang nghiệp vụ",
                    "source_scope": "knowledge",
                    "page_number": chunk.page_number,
                    "quote": chunk.chunk_text,
                }
            )
        sources.sort(key=lambda s: haystack.find(_squash(s["quote"])[:_CHUNK_PROBE_CHARS]))
        return sources
