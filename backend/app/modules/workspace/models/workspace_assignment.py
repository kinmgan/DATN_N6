from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import AssignmentStatus
from app.infrastructure.database import Base, pg_enum


class WorkspaceAssignment(Base):
    """Bảng `workspace_assignments` - Phân công hồ sơ thẩm định."""

    __tablename__ = "workspace_assignments"
    __table_args__ = (
        CheckConstraint(
            "unassigned_at IS NULL OR unassigned_at >= assigned_at", name="ck_wa_unassigned_after_assigned"
        ),
        Index("idx_wa_workspace", "workspace_id"),
        Index("idx_wa_analyst", "analyst_id"),
        Index("idx_wa_admin", "admin_id"),
    )

    assignment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.workspace_id"), nullable=False
    )
    admin_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False
    )  # người phân công (role ADMIN)
    analyst_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False
    )  # người được phân công (role ANALYST)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    unassigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[AssignmentStatus] = mapped_column(
        pg_enum(AssignmentStatus, "assignment_status"),
        nullable=False,
        default=AssignmentStatus.ASSIGNED,
        server_default=text("'ASSIGNED'"),
    )

    workspace: Mapped[Workspace] = relationship(back_populates="assignments", lazy="raise")  # noqa: F821
