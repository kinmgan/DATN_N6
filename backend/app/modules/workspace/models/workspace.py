from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import WorkspaceStatus
from app.infrastructure.database import Base, pg_enum


class Workspace(Base):
    """Bảng `workspaces` - Không gian làm việc thẩm định (1 hồ sơ : tối đa 1 workspace)."""

    __tablename__ = "workspaces"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    credit_application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("credit_applications.application_id"), nullable=False, unique=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[WorkspaceStatus] = mapped_column(
        pg_enum(WorkspaceStatus, "workspace_status"),
        nullable=False,
        default=WorkspaceStatus.CREATED,
        server_default=text("'CREATED'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    assignments: Mapped[list[WorkspaceAssignment]] = relationship(  # noqa: F821
        back_populates="workspace", lazy="raise"
    )
    source_documents: Mapped[list[SourceDocument]] = relationship(  # noqa: F821
        back_populates="workspace", lazy="raise"
    )
