from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database import Base


class ConversationThread(Base):
    """Bảng `conversation_threads` - Luồng hội thoại (composition của workspace)."""

    __tablename__ = "conversation_threads"
    __table_args__ = (Index("idx_threads_workspace", "workspace_id"),)

    thread_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.workspace_id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    # Trigger ở migration 0002 tự cập nhật; onupdate giữ ORM nhất quán.
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()"), onupdate=text("now()")
    )

    turns: Mapped[list[InteractionTurn]] = relationship(  # noqa: F821
        back_populates="thread", lazy="raise", cascade="all, delete-orphan", passive_deletes=True
    )
