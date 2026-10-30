from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import RunStatus, TerminationReason
from app.infrastructure.database import Base, pg_enum


class InvestigationRun(Base):
    """Bảng `investigation_runs` - Phiên điều tra của agent."""

    __tablename__ = "investigation_runs"
    __table_args__ = (
        CheckConstraint("iteration_steps >= 0", name="ck_runs_iteration_steps"),
        CheckConstraint("completed_at IS NULL OR completed_at >= created_at", name="ck_runs_completed_after"),
    )

    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    status: Mapped[RunStatus] = mapped_column(
        pg_enum(RunStatus, "run_status"),
        nullable=False,
        default=RunStatus.RUNNING,
        server_default=text("'RUNNING'"),
    )
    iteration_steps: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    termination_reason: Mapped[TerminationReason | None] = mapped_column(
        pg_enum(TerminationReason, "termination_reason")
    )
    model_name: Mapped[str | None] = mapped_column(String(100))
    model_params: Mapped[Any | None] = mapped_column(JSONB)

    evidences: Mapped[list[Evidence]] = relationship(  # noqa: F821
        back_populates="run", lazy="raise", cascade="all, delete-orphan", passive_deletes=True
    )
