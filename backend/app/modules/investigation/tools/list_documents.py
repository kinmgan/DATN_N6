"""Công cụ `list_documents` — Liệt kê danh mục tài liệu hồ sơ vay (workspace) và quy định nội bộ (knowledge)."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import session_scope
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.knowledge.models import (
    DocumentContent,
    KnowledgeCategory,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
)
from app.modules.workspace.models import SourceDocument

SessionScopeFactory = Callable[[], AbstractAsyncContextManager[AsyncSession]]


def _count_by_field(items: list[dict[str, Any]], field: str) -> dict[str, int]:
    """Đếm số lượng tài liệu theo trường phân loại (`document_type` / `category_title`)."""
    counts: dict[str, int] = {}
    for item in items:
        raw_val = item.get(field)
        label = (
            str(raw_val).strip()
            if raw_val is not None and str(raw_val).strip()
            else "Chưa phân loại"
        )
        counts[label] = counts.get(label, 0) + 1
    return counts


def _build_documents_summary(
    scope: str,
    workspace_docs: list[dict[str, Any]],
    knowledge_docs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Tổng hợp số lượng chính xác bằng Python để LLM không phải tự đếm phần tử mảng JSON."""
    summary: dict[str, Any] = {}
    if scope in ("all", "workspace"):
        summary["workspace_documents_count"] = len(workspace_docs)
        summary["workspace_counts_by_type"] = _count_by_field(workspace_docs, "document_type")
    if scope in ("all", "knowledge"):
        summary["knowledge_documents_count"] = len(knowledge_docs)
        summary["knowledge_counts_by_category"] = _count_by_field(knowledge_docs, "category_title")
    if scope == "all":
        summary["combined_total_count"] = len(workspace_docs) + len(knowledge_docs)
    return summary


class ListDocumentsTool(BaseTool):
    """Liệt kê danh mục tài liệu trong hồ sơ vay (`workspace`) và/hoặc kho tri thức nội bộ (`knowledge`)."""

    name = "list_documents"
    description = (
        "Liệt kê danh mục tất cả tài liệu hiện có trong hồ sơ vay của doanh nghiệp (`workspace`) "
        "và/hoặc văn bản quy định chính sách tín dụng nội bộ (`knowledge`). "
        "Dùng khi chưa rõ hồ sơ có tài liệu và kỳ báo cáo nào, hoặc cần `doc_id` để lọc tìm kiếm. "
        "Trả lời về số lượng tài liệu thì dùng đúng số đếm trong `summary` (`workspace_documents_count`, "
        "`knowledge_documents_count`...), không tự đếm, và tách hồ sơ vay với kho quy định."
    )
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "scope": {
                "type": "string",
                "enum": ["all", "workspace", "knowledge"],
                "default": "all",
                "description": (
                    "Phạm vi tài liệu cần liệt kê: 'workspace' (hồ sơ vay của doanh nghiệp), "
                    "'knowledge' (quy định/chính sách tín dụng nội bộ), hoặc 'all' (cả hai)."
                ),
            }
        },
        "additionalProperties": False,
    }
    read_only = True

    def __init__(
        self,
        workspace_id: uuid.UUID,
        *,
        session_factory: SessionScopeFactory | None = None,
    ) -> None:
        self.workspace_id = workspace_id
        self._session_factory: SessionScopeFactory = session_factory or session_scope

    async def run(self, **kwargs: Any) -> ToolResult:
        scope = str(kwargs.get("scope") or "all").strip().lower()
        if scope not in ("all", "workspace", "knowledge"):
            return ToolResult(
                content={
                    "error": (
                        f"Tham số 'scope' không hợp lệ: '{scope}'. "
                        "Chỉ chấp nhận 'all', 'workspace', hoặc 'knowledge'."
                    )
                },
                is_error=True,
            )

        workspace_docs: list[dict[str, Any]] = []
        knowledge_docs: list[dict[str, Any]] = []

        async with self._session_factory() as session:
            if scope in ("all", "workspace"):
                ws_stmt = (
                    select(
                        SourceDocument.doc_id,
                        SourceDocument.doc_title,
                        SourceDocument.document_type,
                        SourceDocument.content_id,
                        DocumentContent.page_count,
                        DocumentContent.status,
                    )
                    .outerjoin(
                        DocumentContent,
                        SourceDocument.content_id == DocumentContent.content_id,
                    )
                    .where(SourceDocument.workspace_id == self.workspace_id)
                    .order_by(SourceDocument.synced_at.desc())
                )
                ws_rows = (await session.execute(ws_stmt)).all()
                for row in ws_rows:
                    status_val = row.status.value if hasattr(row.status, "value") else row.status
                    workspace_docs.append(
                        {
                            "doc_id": str(row.doc_id),
                            "doc_title": row.doc_title,
                            "document_type": row.document_type,
                            "content_id": str(row.content_id) if row.content_id else None,
                            "page_count": row.page_count,
                            "status": status_val,
                        }
                    )

            if scope in ("all", "knowledge"):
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
                        KnowledgeDocumentVersion.knowledge_document_id.label("doc_id"),
                        KnowledgeDocumentVersion.title.label("doc_title"),
                        KnowledgeCategory.title.label("category_title"),
                        KnowledgeDocumentVersion.content_id,
                        DocumentContent.page_count,
                        DocumentContent.status,
                        KnowledgeDocumentVersion.effective_date,
                        KnowledgeDocumentVersion.expiry_date,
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
                        KnowledgeDocument.knowledge_category_id
                        == KnowledgeCategory.knowledge_category_id,
                    )
                    .join(
                        DocumentContent,
                        KnowledgeDocumentVersion.content_id == DocumentContent.content_id,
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
                    .order_by(KnowledgeDocumentVersion.updated_at.desc())
                )
                kn_rows = (await session.execute(kn_stmt)).all()
                for row in kn_rows:
                    status_val = row.status.value if hasattr(row.status, "value") else row.status
                    knowledge_docs.append(
                        {
                            "doc_id": str(row.doc_id),
                            "doc_title": row.doc_title,
                            "category_title": row.category_title,
                            "content_id": str(row.content_id) if row.content_id else None,
                            "page_count": row.page_count,
                            "status": status_val,
                            "effective_date": (
                                row.effective_date.isoformat() if row.effective_date else None
                            ),
                            "expiry_date": (
                                row.expiry_date.isoformat() if row.expiry_date else None
                            ),
                        }
                    )

        return ToolResult(
            content={
                "summary": _build_documents_summary(scope, workspace_docs, knowledge_docs),
                "workspace_documents": workspace_docs,
                "knowledge_documents": knowledge_docs,
            }
        )
