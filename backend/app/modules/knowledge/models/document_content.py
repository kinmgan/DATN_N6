from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import CHAR

from app.core.enums import DocumentProcessingStatus
from app.infrastructure.database import Base, pg_enum


class DocumentContent(Base):
    """Bảng `document_contents` - Nội dung tệp vật lý, dùng chung cho tài liệu hồ sơ và tri thức.

    Dedupe theo `content_hash` (SHA-256). Vòng đời: PENDING -> TEXT_EXTRACTED -> INDEXED | FAILED.
    """

    __tablename__ = "document_contents"
    __table_args__ = (
        CheckConstraint("file_size_bytes >= 0", name="ck_document_contents_size"),
        CheckConstraint("page_count >= 0", name="ck_document_contents_pages"),
        CheckConstraint("processing_version >= 0", name="ck_document_contents_processing_version"),
    )

    content_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    content_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False, unique=True)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    raw_storage_uri: Mapped[str] = mapped_column(Text, nullable=False)  # MinIO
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
    text_ocr_uri: Mapped[str | None] = mapped_column(Text)  # MinIO, null đến khi trích xuất xong
    # Số lần xử lý (OCR + chunk + embed) đã hoàn tất; tăng mỗi lần ingest lại, đưa vào fingerprint tổng quan.
    processing_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    # Tóm tắt chất lượng OCR của lần xử lý hiện hành (xem `build_ocr_summary`); NULL = chưa có dữ liệu.
    ocr_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    chunks: Mapped[list[DocumentChunk]] = relationship(  # noqa: F821
        back_populates="content", lazy="raise", cascade="all, delete-orphan", passive_deletes=True
    )
