import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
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
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import ApplicationStatus
from app.infrastructure.database import Base
from app.infrastructure.model_types import pg_enum, uuid_pk


class Company(Base):
    __tablename__ = "companies"
    __table_args__ = (CheckConstraint("charter_capital >= 0", name="charter_capital_nonneg"),)

    company_id: Mapped[uuid.UUID] = uuid_pk()
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    charter_capital: Mapped[Decimal | None] = mapped_column(Numeric(20, 2))
    company_type: Mapped[str | None] = mapped_column(String(100))
    legal_representative: Mapped[str | None] = mapped_column(String(255))
    tax_code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    cif_code: Mapped[str | None] = mapped_column(String(50), unique=True)
    business_address: Mapped[str | None] = mapped_column(Text)
    industry: Mapped[str | None] = mapped_column(String(255))
    established_date: Mapped[date | None] = mapped_column(Date)


class CreditApplication(Base):
    __tablename__ = "credit_applications"
    __table_args__ = (
        CheckConstraint("requested_amount > 0", name="requested_amount_pos"),
        CheckConstraint("loan_term_months > 0", name="loan_term_pos"),
        Index("idx_credit_applications_company", "company_id"),
    )

    application_id: Mapped[uuid.UUID] = uuid_pk()  # mã từ LOS
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.company_id"), nullable=False
    )
    requested_amount: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, default="VND", server_default=text("'VND'")
    )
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
    facility_type: Mapped[str] = mapped_column(String(100), nullable=False)
    has_collateral: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
