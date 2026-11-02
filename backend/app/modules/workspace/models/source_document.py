from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database import Base


class SourceDocument(Base):
    """Bảng `source_documents` - Tài liệu hồ sơ vay vốn (trỏ tới `credit_applications`, `workspaces`, `document_contents`)."""

    __tablename__ = "source_documents"
    __table_args__ = (
        UniqueConstraint("application_id", "source_url"),
        UniqueConstraint("workspace_id", "content_id"),
        Index("idx_source_documents_application", "application_id"),
        Index("idx_source_documents_workspace", "workspace_id"),
        Index("idx_source_documents_content", "content_id"),
    )

    doc_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("credit_applications.application_id"), nullable=False
    )
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.workspace_id")
    )
    content_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("document_contents.content_id")
    )
    doc_title: Mapped[str] = mapped_column(String(500), nullable=False)
    document_type: Mapped[str | None] = mapped_column(String(100))  # báo cáo tài chính, nghị quyết HĐQT...
    source_url: Mapped[str] = mapped_column(Text, nullable=False)  # URI/URL tệp ở DMS/R2, chỉ để truy vết & đồng bộ
    synced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    application: Mapped[CreditApplication] = relationship(back_populates="source_documents", lazy="raise")  # noqa: F821
    workspace: Mapped[Workspace | None] = relationship(back_populates="source_documents", lazy="raise")  # noqa: F821
