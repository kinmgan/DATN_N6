from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import FeedbackReason, RatingEnum
from app.infrastructure.database import Base, pg_enum


class Feedback(Base):
    """Bảng `feedbacks` - Đánh giá phản hồi lượt trả lời (mỗi user 1 lần / turn)."""

    __tablename__ = "feedbacks"
    __table_args__ = (
        UniqueConstraint("user_id", "turn_id"),
        Index("idx_feedbacks_turn", "turn_id"),
    )

    feedback_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False
    )
    turn_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("interaction_turns.turn_id", ondelete="CASCADE"), nullable=False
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
