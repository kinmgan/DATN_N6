from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base


class ExternalQueryRecord(Base):
    """Bảng `external_query_records` - Nhật ký truy vấn hệ thống ngoài (đồng thời là nhật ký kiểm toán UC-04).

    APPEND-ONLY: migration 0002 chặn UPDATE/DELETE bằng trigger (NFR-004). Chỉ INSERT.
    Đúng một trong `user_id` (người truy vấn) hoặc `run_id` (agent truy vấn).
    """

    __tablename__ = "external_query_records"
    __table_args__ = (
        CheckConstraint("num_nonnulls(user_id, run_id) = 1", name="ck_eqr_actor_exactly_one"),
        CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date", name="ck_eqr_date_range"
        ),
        Index("idx_eqr_workspace", "workspace_id"),
        Index("idx_eqr_source", "external_source_system_id"),
        Index("idx_eqr_user", "user_id"),
        Index("idx_eqr_run", "run_id"),
        # Index kiểm toán thêm ở migration 0004 (khai báo lại để model khớp DB).
        Index("ix_eqr_queried_at", text("queried_at DESC")),
        Index("ix_eqr_ws_queried", "workspace_id", text("queried_at DESC")),
        Index(
            "ix_eqr_user_queried",
            "user_id",
            text("queried_at DESC"),
            postgresql_where=text("user_id IS NOT NULL"),
        ),
        Index("ix_eqr_run", "run_id", postgresql_where=text("run_id IS NOT NULL")),
    )

    record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.workspace_id", ondelete="CASCADE"), nullable=False
    )
    external_source_system_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("external_source_systems.external_source_system_id"), nullable=False
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.user_id"))
    run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("investigation_runs.run_id", ondelete="CASCADE")
    )
    lookup_key: Mapped[str] = mapped_column(String(500), nullable=False)
    response_result: Mapped[Any | None] = mapped_column(JSONB)
    response_status: Mapped[str | None] = mapped_column(String(100))  # SUCCESS | FAILED | TIMEOUT
    queried_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
