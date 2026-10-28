import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import FeedbackReason, RatingEnum, TurnStatus
from app.infrastructure.database import Base
from app.infrastructure.model_types import pg_enum, uuid_pk


class ConversationThread(Base):
    __tablename__ = "conversation_threads"
    __table_args__ = (Index("idx_threads_workspace", "workspace_id"),)

    thread_id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.workspace_id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class InteractionTurn(Base):
    __tablename__ = "interaction_turns"
    __table_args__ = (
        Index("idx_turns_thread", "thread_id", "created_at"),
        Index("idx_turns_user", "user_id"),
    )

    turn_id: Mapped[uuid.UUID] = uuid_pk()
    thread_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("conversation_threads.thread_id", ondelete="CASCADE"),
        nullable=False,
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


class Bookmark(Base):
    __tablename__ = "bookmarks"
    __table_args__ = (
        UniqueConstraint("user_id", "turn_id"),
        Index("idx_bookmarks_turn", "turn_id"),
    )

    bookmark_id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False
    )
    turn_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("interaction_turns.turn_id", ondelete="CASCADE"),
        nullable=False,
    )
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class Feedback(Base):
    __tablename__ = "feedbacks"
    __table_args__ = (
        UniqueConstraint("user_id", "turn_id"),
        Index("idx_feedbacks_turn", "turn_id"),
    )

    feedback_id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False
    )
    turn_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("interaction_turns.turn_id", ondelete="CASCADE"),
        nullable=False,
    )
    rating: Mapped[RatingEnum] = mapped_column(pg_enum(RatingEnum, "rating_enum"), nullable=False)
    reasons: Mapped[list[FeedbackReason]] = mapped_column(
        ARRAY(pg_enum(FeedbackReason, "feedback_reason_enum")),
        nullable=False,
        default=list,
        server_default=text("'{}'"),
    )
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
