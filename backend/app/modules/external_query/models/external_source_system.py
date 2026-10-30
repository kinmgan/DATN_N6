from __future__ import annotations

import uuid

from sqlalchemy import String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import SourceSystemStatus
from app.infrastructure.database import Base, pg_enum


class ExternalSourceSystem(Base):
    """Bảng `external_source_systems` - Hệ thống nguồn ngoài (CIC, T24, DMS, LOS)."""

    __tablename__ = "external_source_systems"

    external_source_system_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    system_name: Mapped[str] = mapped_column(String(255), nullable=False)
    system_code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[SourceSystemStatus] = mapped_column(
        pg_enum(SourceSystemStatus, "source_system_status"),
        nullable=False,
        default=SourceSystemStatus.HEALTHY,
        server_default=text("'HEALTHY'"),
    )
