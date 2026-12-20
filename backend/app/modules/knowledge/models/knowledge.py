from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database import Base


class KnowledgeCategory(Base):
    """Bảng `knowledge_categories` - Danh mục tài liệu tri thức."""

    __tablename__ = "knowledge_categories"

    knowledge_category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    documents: Mapped[list[KnowledgeDocument]] = relationship(back_populates="category", lazy="raise")


class KnowledgeDocument(Base):
    """Bảng `knowledge_documents` - Tài liệu tri thức (định danh logic; nội dung nằm ở các version)."""

    __tablename__ = "knowledge_documents"
    __table_args__ = (Index("idx_knowledge_documents_category", "knowledge_category_id"),)

    doc_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    knowledge_category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("knowledge_categories.knowledge_category_id"), nullable=False
    )

    category: Mapped[KnowledgeCategory] = relationship(back_populates="documents", lazy="raise")
    versions: Mapped[list[KnowledgeDocumentVersion]] = relationship(
        back_populates="document", lazy="raise"
    )


class KnowledgeDocumentVersion(Base):
    """Bảng `knowledge_document_versions` - Phiên bản tài liệu tri thức."""

    __tablename__ = "knowledge_document_versions"
    __table_args__ = (
        UniqueConstraint("knowledge_document_id", "version_number"),
        CheckConstraint("version_number > 0", name="ck_kdv_version_number"),
        CheckConstraint(
            "expiry_date IS NULL OR effective_date IS NULL OR expiry_date >= effective_date",
            name="ck_kdv_effective_range",
        ),
        Index("idx_kdv_content", "content_id"),
        Index("idx_kdv_updated_by", "updated_by", postgresql_where=text("updated_by IS NOT NULL")),
    )

    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    knowledge_document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("knowledge_documents.doc_id"), nullable=False
    )
    content_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("document_contents.content_id"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    effective_date: Mapped[date | None] = mapped_column(Date)
    expiry_date: Mapped[date | None] = mapped_column(Date)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()"), onupdate=text("now()")
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.user_id", ondelete="SET NULL")
    )

    document: Mapped[KnowledgeDocument] = relationship(back_populates="versions", lazy="raise")
