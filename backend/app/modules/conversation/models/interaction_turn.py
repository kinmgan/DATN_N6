from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import TurnStatus
from app.infrastructure.database import Base, pg_enum


class InteractionTurn(Base):
    """Bảng `interaction_turns` - Lượt hỏi - đáp. `investigation_run_id` 0..1 (UNIQUE)."""

    __tablename__ = "interaction_turns"
    __table_args__ = (
        Index("idx_turns_thread", "thread_id", "created_at"),
        Index("idx_turns_user", "user_id"),
    )

    turn_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    thread_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversation_threads.thread_id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False
    )
    investigation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("investigation_runs.run_id"), unique=True
    )
    user_query: Mapped[str] = mapped_column(Text, nullable=False)
    final_answer: Mapped[str | None] = mapped_column(Text)
    status: Mapped[TurnStatus] = mapped_column(
        pg_enum(TurnStatus, "turn_status"),
        nullable=False,
        default=TurnStatus.RECEIVED,
        server_default=text("'RECEIVED'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    thread: Mapped[ConversationThread] = relationship(back_populates="turns", lazy="raise")  # noqa: F821
