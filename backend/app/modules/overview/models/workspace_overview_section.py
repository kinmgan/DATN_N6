from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base


class WorkspaceOverviewSection(Base):
    """Bảng `workspace_overview_sections` - Kết quả overview theo (hồ sơ x section) -> 1 InteractionTurn.

    Dòng mới nhất của mỗi (workspace, section) là bản hiện hành; dòng cũ là lịch sử.
    Nội dung/trạng thái/bằng chứng lấy từ turn, không lưu trùng.
    """

    __tablename__ = "workspace_overview_sections"
    __table_args__ = (
        Index("idx_wos_ws_section", "workspace_id", "section_id", text("created_at DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.workspace_id", ondelete="CASCADE"), nullable=False
    )
    # RESTRICT: section đã có kết quả thì chỉ được ẩn (is_active = false), không xóa cứng.
    section_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("overview_template_sections.section_id"), nullable=False
    )
    turn_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("interaction_turns.turn_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    source_fingerprint: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
