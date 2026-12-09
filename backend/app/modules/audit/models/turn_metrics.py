from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, SmallInteger, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base


class TurnMetrics(Base):
    """Bảng `turn_metrics` - Số đo hiệu năng của mỗi lượt hỏi (mili-giây, gốc thời gian = lúc nhận yêu cầu).

    Cột nào NULL nghĩa là lượt đó không đo được mốc ấy (lượt cũ, lượt lỗi trước khi mô hình trả chữ...),
    KHÔNG phải 0: truy vấn percentile phải lọc `IS NOT NULL`.
    """

    __tablename__ = "turn_metrics"
    __table_args__ = (
        CheckConstraint(
            "ttft_ms IS NULL OR first_text_ms IS NULL OR ttft_ms <= first_text_ms",
            name="ck_turn_metrics_ttft_first_text",
        ),
        CheckConstraint(
            "first_text_ms IS NULL OR last_text_ms IS NULL OR first_text_ms <= last_text_ms",
            name="ck_turn_metrics_first_last_text",
        ),
        Index("ix_turn_metrics_created", text("created_at DESC")),
        Index("ix_turn_metrics_model_created", "model_name", text("created_at DESC")),
        Index("ix_turn_metrics_origin_created", "origin", text("created_at DESC")),
    )

    turn_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("interaction_turns.turn_id", ondelete="CASCADE"), primary_key=True
    )
    run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("investigation_runs.run_id", ondelete="SET NULL")
    )
    # CHAT = chuyên viên hỏi trong hội thoại; APPRAISAL = lượt sinh nền của trang thẩm định (không có người chờ,
    # ngân sách lớn hơn) -> tách ra để không làm lệch độ trễ của chat.
    origin: Mapped[str] = mapped_column(String(20), nullable=False, default="CHAT", server_default=text("'CHAT'"))
    model_name: Mapped[str | None] = mapped_column(String(100))
    ttft_ms: Mapped[int | None] = mapped_column(Integer)
    first_text_ms: Mapped[int | None] = mapped_column(Integer)
    last_text_ms: Mapped[int | None] = mapped_column(Integer)
    total_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    thinking_ms: Mapped[int | None] = mapped_column(Integer)
    generating_ms: Mapped[int | None] = mapped_column(Integer)
    tool_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    llm_calls: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, server_default=text("0"))
    tool_calls: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
