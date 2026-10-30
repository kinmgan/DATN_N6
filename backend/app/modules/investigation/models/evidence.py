from __future__ import annotations

import uuid

from sqlalchemy import Float, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database import Base


class Evidence(Base):
    """Bảng `evidences` - Bằng chứng agent trích xuất trong một run."""

    __tablename__ = "evidences"
    __table_args__ = (Index("idx_evidences_run", "run_id"),)

    evidence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("investigation_runs.run_id", ondelete="CASCADE"), nullable=False
    )
    extracted_content: Mapped[str] = mapped_column(Text, nullable=False)
    reasoning_notes: Mapped[str | None] = mapped_column(Text)
    confidence_score: Mapped[float | None] = mapped_column(Float(53))  # DOUBLE PRECISION

    run: Mapped[InvestigationRun] = relationship(back_populates="evidences", lazy="raise")  # noqa: F821
    citations: Mapped[list[Citation]] = relationship(  # noqa: F821
        back_populates="evidence", lazy="raise", cascade="all, delete-orphan", passive_deletes=True
    )
