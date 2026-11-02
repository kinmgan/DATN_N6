from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import ApplicationStatus
from app.infrastructure.database import Base, pg_enum


class CreditApplication(Base):
    """Bảng `credit_applications` - Hồ sơ đề nghị cấp tín dụng (mã do LOS cấp)."""

    __tablename__ = "credit_applications"
    __table_args__ = (
        CheckConstraint("requested_amount > 0", name="ck_credit_applications_amount"),
        CheckConstraint("loan_term_months > 0", name="ck_credit_applications_term"),
        Index("idx_credit_applications_company", "company_id"),
    )

    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )  # mã từ LOS: khi nạp hồ sơ hãy truyền application_id của LOS, không để tự sinh
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.company_id"), nullable=False
    )
    requested_amount: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="VND", server_default="VND")
    loan_term_months: Mapped[int] = mapped_column(Integer, nullable=False)
    loan_purpose: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ApplicationStatus] = mapped_column(
        pg_enum(ApplicationStatus, "application_status"),
        nullable=False,
        default=ApplicationStatus.ONBOARDED,
        server_default=text("'ONBOARDED'"),
    )
    onboard_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    facility_type: Mapped[str] = mapped_column(String(100), nullable=False)  # vay món, hạn mức, thấu chi, bảo lãnh
    has_collateral: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("FALSE")
    )

    company: Mapped[Company] = relationship(back_populates="applications", lazy="raise")  # noqa: F821
    source_documents: Mapped[list[SourceDocument]] = relationship(  # noqa: F821
        back_populates="application", lazy="raise"
    )
