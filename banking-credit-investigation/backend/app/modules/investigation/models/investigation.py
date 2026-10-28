import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import RunStatus, TerminationReason
from app.infrastructure.database import Base
from app.infrastructure.model_types import pg_enum, uuid_pk


class InvestigationRun(Base):
    __tablename__ = "investigation_runs"
    __table_args__ = (
        CheckConstraint("iteration_steps >= 0", name="iteration_steps_nonneg"),
        CheckConstraint("completed_at IS NULL OR completed_at >= created_at", name="completed_after_created"),
    )

    run_id: Mapped[uuid.UUID] = uuid_pk()
    status: Mapped[RunStatus] = mapped_column(
        pg_enum(RunStatus, "run_status"),
        nullable=False,
        default=RunStatus.RUNNING,
        server_default=text("'RUNNING'"),
    )
    iteration_steps: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    termination_reason: Mapped[TerminationReason | None] = mapped_column(
        pg_enum(TerminationReason, "termination_reason")
    )
    model_name: Mapped[str | None] = mapped_column(String(100))
    model_params: Mapped[dict | None] = mapped_column(JSONB)


class Evidence(Base):
    __tablename__ = "evidences"
    __table_args__ = (Index("idx_evidences_run", "run_id"),)

    evidence_id: Mapped[uuid.UUID] = uuid_pk()
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("investigation_runs.run_id", ondelete="CASCADE"),
        nullable=False,
    )
    extracted_content: Mapped[str] = mapped_column(Text, nullable=False)
    reasoning_notes: Mapped[str | None] = mapped_column(Text)
    confidence_score: Mapped[float | None] = mapped_column(Float)


class Citation(Base):
    __tablename__ = "citations"
    __table_args__ = (Index("idx_citations_evidence", "evidence_id"),)

    citation_id: Mapped[uuid.UUID] = uuid_pk()
    evidence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evidences.evidence_id", ondelete="CASCADE"),
        nullable=False,
    )
    quote_snippet: Mapped[str] = mapped_column(Text, nullable=False)


class CitationReference(Base):
    __tablename__ = "citation_references"
    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(document_chunk_id, external_query_record_id) = 1",
            name="chunk_xor_record",
        ),
        Index("idx_cr_chunk", "document_chunk_id"),
        Index("idx_cr_record", "external_query_record_id"),
    )

    source_id: Mapped[uuid.UUID] = uuid_pk()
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
