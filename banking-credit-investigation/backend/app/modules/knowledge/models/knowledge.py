import uuid
from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import CHAR, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import DocumentProcessingStatus
from app.infrastructure.database import Base
from app.infrastructure.model_types import pg_enum, uuid_pk


class DocumentContent(Base):
    """Nội dung tệp vật lý, dùng chung cho tài liệu hồ sơ và tài liệu tri thức."""

    __tablename__ = "document_contents"
    __table_args__ = (
        CheckConstraint("file_size_bytes >= 0", name="file_size_nonneg"),
        CheckConstraint("page_count >= 0", name="page_count_nonneg"),
    )

    content_id: Mapped[uuid.UUID] = uuid_pk()
    content_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False, unique=True)  # SHA-256
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    raw_storage_uri: Mapped[str] = mapped_column(Text, nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    status: Mapped[DocumentProcessingStatus] = mapped_column(
        pg_enum(DocumentProcessingStatus, "document_processing_status"),
        nullable=False,
        default=DocumentProcessingStatus.PENDING,
        server_default=text("'PENDING'"),
    )
    text_ocr_uri: Mapped[str | None] = mapped_column(Text)


class KnowledgeCategory(Base):
    __tablename__ = "knowledge_categories"

    knowledge_category_id: Mapped[uuid.UUID] = uuid_pk()
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"
    __table_args__ = (Index("idx_knowledge_documents_category", "knowledge_category_id"),)

    doc_id: Mapped[uuid.UUID] = uuid_pk()
    knowledge_category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("knowledge_categories.knowledge_category_id"),
        nullable=False,
    )


class KnowledgeDocumentVersion(Base):
    __tablename__ = "knowledge_document_versions"
    __table_args__ = (
        UniqueConstraint("knowledge_document_id", "version_number"),
        CheckConstraint("version_number > 0", name="version_number_pos"),
        CheckConstraint(
            "expiry_date IS NULL OR effective_date IS NULL OR expiry_date >= effective_date",
            name="expiry_after_effective",
        ),
        Index("idx_kdv_content", "content_id"),
    )

    version_id: Mapped[uuid.UUID] = uuid_pk()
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
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    __table_args__ = (
        CheckConstraint("page_number > 0", name="page_number_pos"),
        CheckConstraint("paragraph_index >= 0", name="paragraph_index_nonneg"),
        CheckConstraint("embedding_dim > 0", name="embedding_dim_pos"),
        CheckConstraint(
            "embedding IS NULL OR embedding_dim IS NULL OR vector_dims(embedding) = embedding_dim",
            name="embedding_dim_matches",
        ),
        Index("idx_chunks_content", "content_id"),
        Index(
            "idx_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    chunk_id: Mapped[uuid.UUID] = uuid_pk()
    content_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("document_contents.content_id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer)
    paragraph_index: Mapped[int | None] = mapped_column(Integer)
    bounding_boxes: Mapped[dict | list | None] = mapped_column(JSONB)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(1024))
    embedding_model: Mapped[str | None] = mapped_column(String(100))
    embedding_dim: Mapped[int | None] = mapped_column(Integer)
