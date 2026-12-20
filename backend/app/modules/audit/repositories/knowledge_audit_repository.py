"""Read-only repository kiểm toán Kho tri thức (KB) trên 4 bảng KB + citations (0 migration)."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import ColumnElement, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.dtos.audit import KbAuditFilter
from app.modules.conversation.models.conversation_thread import ConversationThread
from app.modules.conversation.models.interaction_turn import InteractionTurn
from app.modules.credit.models.company import Company
from app.modules.credit.models.credit_application import CreditApplication
from app.modules.identity.models.user import User
from app.modules.investigation.models.citation import Citation, CitationReference
from app.modules.investigation.models.evidence import Evidence
from app.modules.investigation.models.investigation_run import InvestigationRun
from app.modules.knowledge.models import (
    DocumentChunk,
    DocumentContent,
    KnowledgeCategory,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
)
from app.modules.workspace.models.workspace import Workspace


def compute_effective_status(
    *,
    version_number: int,
    latest_version_number: int,
    effective_date: date | None,
    expiry_date: date | None,
    ref_date: date | None = None,
) -> str:
    """Tính trạng thái hiệu lực thực tế của 1 phiên bản KB (khớp quy tắc auto lấy version mới nhất)."""
    if version_number < latest_version_number:
        return "SUPERSEDED"
    today = ref_date or date.today()
    if effective_date is not None and effective_date > today:
        return "UPCOMING"
    if expiry_date is not None and expiry_date < today:
        return "EXPIRED"
    return "ACTIVE"


class KnowledgeAuditRepository:
    """Truy vấn READ-ONLY lịch sử phiên bản KB và truy vết trích dẫn của AI Agent."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _base_subqueries(self):
        latest_sub = (
            select(
                KnowledgeDocumentVersion.knowledge_document_id.label("doc_id"),
                func.max(KnowledgeDocumentVersion.version_number).label("latest_ver"),
            )
            .group_by(KnowledgeDocumentVersion.knowledge_document_id)
            .subquery()
        )
        citation_sub = (
            select(
                DocumentChunk.content_id.label("content_id"),
                func.count(func.distinct(Citation.citation_id)).label("citation_count"),
                func.max(InvestigationRun.created_at).label("last_cited_at"),
            )
            .join(CitationReference, CitationReference.document_chunk_id == DocumentChunk.chunk_id)
            .join(Citation, Citation.citation_id == CitationReference.citation_id)
            .join(Evidence, Evidence.evidence_id == Citation.evidence_id)
            .join(InvestigationRun, InvestigationRun.run_id == Evidence.run_id)
            .group_by(DocumentChunk.content_id)
            .subquery()
        )
        return latest_sub, citation_sub

    def _effective_status_expr(self, latest_sub: Any) -> ColumnElement[str]:
        today = func.current_date()
        return case(
            (KnowledgeDocumentVersion.version_number < latest_sub.c.latest_ver, "SUPERSEDED"),
            (
                (KnowledgeDocumentVersion.effective_date.is_not(None))
                & (KnowledgeDocumentVersion.effective_date > today),
                "UPCOMING",
            ),
            (
                (KnowledgeDocumentVersion.expiry_date.is_not(None))
                & (KnowledgeDocumentVersion.expiry_date < today),
                "EXPIRED",
            ),
            else_="ACTIVE",
        )

    def _build_filtered_query(self, f: KbAuditFilter):
        latest_sub, citation_sub = self._base_subqueries()
        eff_expr = self._effective_status_expr(latest_sub).label("effective_status")
        cit_count_expr = func.coalesce(citation_sub.c.citation_count, 0).label("citation_count")

        stmt = (
            select(
                KnowledgeDocumentVersion.version_id,
                KnowledgeDocumentVersion.knowledge_document_id.label("doc_id"),
                KnowledgeDocumentVersion.content_id,
                KnowledgeDocument.knowledge_category_id.label("category_id"),
                KnowledgeCategory.title.label("category_title"),
                KnowledgeDocumentVersion.version_number,
                latest_sub.c.latest_ver.label("latest_version_number"),
                KnowledgeDocumentVersion.title,
                KnowledgeDocumentVersion.effective_date,
                KnowledgeDocumentVersion.expiry_date,
                eff_expr,
                DocumentContent.status.label("processing_status"),
                DocumentContent.content_hash,
                DocumentContent.mime_type,
                DocumentContent.file_size_bytes,
                DocumentContent.page_count,
                KnowledgeDocumentVersion.updated_at,
                KnowledgeDocumentVersion.updated_by.label("updated_by_id"),
                User.username.label("updated_by_username"),
                cit_count_expr,
                citation_sub.c.last_cited_at,
            )
            .join(
                latest_sub,
                latest_sub.c.doc_id == KnowledgeDocumentVersion.knowledge_document_id,
            )
            .join(
                KnowledgeDocument,
                KnowledgeDocument.doc_id == KnowledgeDocumentVersion.knowledge_document_id,
            )
            .join(
                KnowledgeCategory,
                KnowledgeCategory.knowledge_category_id == KnowledgeDocument.knowledge_category_id,
            )
            .join(
                DocumentContent,
                DocumentContent.content_id == KnowledgeDocumentVersion.content_id,
            )
            .outerjoin(
                User,
                User.user_id == KnowledgeDocumentVersion.updated_by,
            )
            .outerjoin(
                citation_sub,
                citation_sub.c.content_id == KnowledgeDocumentVersion.content_id,
            )
        )

        conds: list[ColumnElement[bool]] = []
        if f.since is not None:
            conds.append(KnowledgeDocumentVersion.updated_at >= f.since)
        if f.until is not None:
            conds.append(KnowledgeDocumentVersion.updated_at <= f.until)
        if f.category_id is not None:
            conds.append(KnowledgeDocument.knowledge_category_id == f.category_id)
        if f.doc_id is not None:
            conds.append(KnowledgeDocumentVersion.knowledge_document_id == f.doc_id)
        if f.q:
            pattern = f"%{f.q}%"
            conds.append(
                or_(
                    KnowledgeDocumentVersion.title.ilike(pattern),
                    KnowledgeCategory.title.ilike(pattern),
                )
            )
        if f.effective_status is not None:
            conds.append(self._effective_status_expr(latest_sub) == f.effective_status)
        if f.processing_status is not None:
            conds.append(DocumentContent.status == f.processing_status)
        if f.cited_only:
            conds.append(func.coalesce(citation_sub.c.citation_count, 0) > 0)

        if conds:
            stmt = stmt.where(*conds)
        return stmt

    async def list_versions(self, f: KbAuditFilter) -> list[Any]:
        stmt = self._build_filtered_query(f)
        order_col = (
            KnowledgeDocumentVersion.updated_at.asc()
            if f.sort == "asc"
            else KnowledgeDocumentVersion.updated_at.desc()
        )
        stmt = (
            stmt.order_by(order_col, KnowledgeDocumentVersion.version_number.desc())
            .offset(f.offset)
            .limit(f.limit)
        )
        return list((await self.session.execute(stmt)).all())

    async def count_versions(self, f: KbAuditFilter) -> int:
        base = self._build_filtered_query(f).subquery()
        return int(await self.session.scalar(select(func.count()).select_from(base)) or 0)

    async def get_summary(self, f: KbAuditFilter) -> dict[str, Any]:
        base = self._build_filtered_query(f).subquery()

        agg_row = (
            await self.session.execute(
                select(
                    func.count().label("total_versions"),
                    func.count(func.distinct(base.c.doc_id)).label("total_documents"),
                    func.coalesce(func.sum(base.c.citation_count), 0).label("total_citations"),
                    func.count().filter(base.c.citation_count > 0).label("cited_versions"),
                )
            )
        ).one()

        eff_rows = (
            await self.session.execute(
                select(base.c.effective_status, func.count().label("cnt")).group_by(
                    base.c.effective_status
                )
            )
        ).all()
        proc_rows = (
            await self.session.execute(
                select(base.c.processing_status, func.count().label("cnt")).group_by(
                    base.c.processing_status
                )
            )
        ).all()

        return {
            "total_versions": int(agg_row.total_versions or 0),
            "total_documents": int(agg_row.total_documents or 0),
            "total_citations": int(agg_row.total_citations or 0),
            "cited_versions": int(agg_row.cited_versions or 0),
            "by_effective_status": {str(r[0]): int(r[1]) for r in eff_rows},
            "by_processing_status": {
                (r[0].value if hasattr(r[0], "value") else str(r[0])): int(r[1]) for r in proc_rows
            },
        }

    async def get_version_row(self, version_id: uuid.UUID) -> Any | None:
        empty_filter = KbAuditFilter(
            since=None,
            until=None,
            category_id=None,
            doc_id=None,
            q=None,
            effective_status=None,
            processing_status=None,
            cited_only=False,
            sort="desc",
            offset=0,
            limit=1,
        )
        stmt = self._build_filtered_query(empty_filter).where(
            KnowledgeDocumentVersion.version_id == version_id
        )
        return (await self.session.execute(stmt)).first()

    async def list_citations_for_content(
        self, content_id: uuid.UUID, *, limit: int = 50
    ) -> list[Any]:
        """Lấy danh sách các lượt Agent trích dẫn gần nhất cho 1 `content_id` của phiên bản KB."""
        stmt = (
            select(
                Citation.citation_id,
                InvestigationRun.run_id,
                InteractionTurn.turn_id,
                Workspace.workspace_id,
                Workspace.application_id,
                Company.company_name,
                Company.tax_code,
                InteractionTurn.user_query,
                Citation.quote_snippet,
                DocumentChunk.page_number,
                InvestigationRun.created_at.label("cited_at"),
            )
            .join(CitationReference, CitationReference.citation_id == Citation.citation_id)
            .join(DocumentChunk, DocumentChunk.chunk_id == CitationReference.document_chunk_id)
            .join(Evidence, Evidence.evidence_id == Citation.evidence_id)
            .join(InvestigationRun, InvestigationRun.run_id == Evidence.run_id)
            .outerjoin(
                InteractionTurn,
                InteractionTurn.investigation_run_id == InvestigationRun.run_id,
            )
            .outerjoin(
                ConversationThread,
                ConversationThread.thread_id == InteractionTurn.thread_id,
            )
            .outerjoin(Workspace, Workspace.workspace_id == ConversationThread.workspace_id)
            .outerjoin(
                CreditApplication,
                CreditApplication.application_id == Workspace.application_id,
            )
            .outerjoin(Company, Company.company_id == CreditApplication.company_id)
            .where(DocumentChunk.content_id == content_id)
            .order_by(InvestigationRun.created_at.desc())
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).all())
