from __future__ import annotations

import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database import Base


class Citation(Base):
    """Bảng `citations` - Trích dẫn cụ thể trong bằng chứng (Evidence 1 : 1..* Citation)."""

    __tablename__ = "citations"
    __table_args__ = (Index("idx_citations_evidence", "evidence_id"),)

    citation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    evidence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evidences.evidence_id", ondelete="CASCADE"), nullable=False
    )
    quote_snippet: Mapped[str] = mapped_column(Text, nullable=False)

    evidence: Mapped[Evidence] = relationship(back_populates="citations", lazy="raise")  # noqa: F821
    reference: Mapped[CitationReference | None] = relationship(
        back_populates="citation", lazy="raise", uselist=False, cascade="all, delete-orphan", passive_deletes=True
    )


class CitationReference(Base):
    """Bảng `citation_references` - Nguồn của trích dẫn: đúng một trong chunk tài liệu HOẶC bản ghi truy vấn ngoài."""

    __tablename__ = "citation_references"
    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(document_chunk_id, external_query_record_id) = 1", name="ck_cr_exactly_one_source"
        ),
        Index("idx_cr_chunk", "document_chunk_id"),
        Index("idx_cr_record", "external_query_record_id"),
    )

    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    citation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("citations.citation_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    document_chunk_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("document_chunks.chunk_id")
    )
    external_query_record_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("external_query_records.record_id")
    )

    citation: Mapped[Citation] = relationship(back_populates="reference", lazy="raise")
