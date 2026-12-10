from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql.elements import ColumnElement

from app.infrastructure.database import Base

EMBEDDING_DIM = 1024  # khớp vector(1024) trong schema.sql; đổi cần migration + settings.embedding_dim


class DocumentChunk(Base):
    """Bảng `document_chunks` - Phân đoạn văn bản + vector nhúng (pgvector).

    Không xóa chunk khi xử lý lại tài liệu: bản cũ được đánh dấu `superseded_at` (vẫn mở được từ trích dẫn),
    mọi truy vấn tìm kiếm/hiển thị dùng `DocumentChunk.is_current()`.
    """

    __tablename__ = "document_chunks"
    __table_args__ = (
        CheckConstraint("page_number > 0", name="ck_document_chunks_page"),
        CheckConstraint("paragraph_index >= 0", name="ck_document_chunks_paragraph"),
        CheckConstraint("embedding_dim > 0", name="ck_document_chunks_dim"),
        CheckConstraint(
            "embedding IS NULL OR embedding_dim IS NULL OR vector_dims(embedding) = embedding_dim",
            name="ck_document_chunks_dim_matches",
        ),
        CheckConstraint("processing_version > 0", name="ck_document_chunks_processing_version"),
        Index("idx_chunks_content", "content_id"),
        Index(
            "idx_chunks_current",
            "content_id",
            "page_number",
            "paragraph_index",
            postgresql_where=text("superseded_at IS NULL"),
        ),
        Index(
            "idx_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    chunk_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    content_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("document_contents.content_id", ondelete="CASCADE"), nullable=False
    )
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer)
    paragraph_index: Mapped[int | None] = mapped_column(Integer)
    bounding_boxes: Mapped[Any | None] = mapped_column(JSONB)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    embedding_model: Mapped[str | None] = mapped_column(String(100))
    embedding_dim: Mapped[int | None] = mapped_column(Integer)
    processing_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default=text("1"))
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    content: Mapped[DocumentContent] = relationship(back_populates="chunks", lazy="raise")  # noqa: F821

    @classmethod
    def is_current(cls) -> ColumnElement[bool]:
        """Điều kiện WHERE: chỉ chunk thuộc lần xử lý hiện hành."""
        return cls.superseded_at.is_(None)
