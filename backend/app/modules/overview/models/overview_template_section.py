from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base


class OverviewTemplateSection(Base):
    """Bảng `overview_template_sections` - Section của template: câu hỏi cho bot + cách hiển thị."""

    __tablename__ = "overview_template_sections"
    __table_args__ = (
        CheckConstraint("position >= 0", name="ck_ots_position"),
        CheckConstraint("width IN ('FULL', 'HALF')", name="ck_ots_width"),
        CheckConstraint("style IN ('DEFAULT', 'HIGHLIGHT', 'WARNING')", name="ck_ots_style"),
        Index("idx_ots_template", "template_id", "position"),
    )

    section_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("overview_templates.template_id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    width: Mapped[str] = mapped_column(
        String(10), nullable=False, default="FULL", server_default=text("'FULL'")
    )
    style: Mapped[str] = mapped_column(
        String(20), nullable=False, default="DEFAULT", server_default=text("'DEFAULT'")
    )
    icon: Mapped[str | None] = mapped_column(String(50))
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()"), onupdate=text("now()")
    )
