import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import SourceSystemStatus
from app.infrastructure.database import Base
from app.infrastructure.model_types import pg_enum, uuid_pk


class ExternalSourceSystem(Base):
    __tablename__ = "external_source_systems"

    external_source_system_id: Mapped[uuid.UUID] = uuid_pk()
    system_name: Mapped[str] = mapped_column(String(255), nullable=False)
    system_code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[SourceSystemStatus] = mapped_column(
        pg_enum(SourceSystemStatus, "source_system_status"),
        nullable=False,
        default=SourceSystemStatus.HEALTHY,
        server_default=text("'HEALTHY'"),
    )


class ExternalQueryRecord(Base):
    """Bản ghi audit append-only (UPDATE/DELETE bị chặn bởi trigger trong migration 0002)."""

    __tablename__ = "external_query_records"
    __table_args__ = (
        CheckConstraint("num_nonnulls(user_id, run_id) = 1", name="user_xor_run"),
        CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date", name="date_range"
        ),
        Index("idx_eqr_workspace", "workspace_id"),
        Index("idx_eqr_source", "external_source_system_id"),
        Index("idx_eqr_user", "user_id"),
        Index("idx_eqr_run", "run_id"),
    )

    record_id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.workspace_id", ondelete="CASCADE"),
        nullable=False,
    )
    external_source_system_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("external_source_systems.external_source_system_id"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.user_id")
    )
    run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("investigation_runs.run_id", ondelete="CASCADE")
    )
    lookup_key: Mapped[str] = mapped_column(String(500), nullable=False)
    response_result: Mapped[dict | list | None] = mapped_column(JSONB)
    response_status: Mapped[str | None] = mapped_column(String(100))
    queried_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
