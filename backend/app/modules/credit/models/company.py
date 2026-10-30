from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, Numeric, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database import Base


class Company(Base):
    """Bảng `companies` - Doanh nghiệp vay."""

    __tablename__ = "companies"
    __table_args__ = (CheckConstraint("charter_capital >= 0", name="ck_companies_charter_capital"),)

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    charter_capital: Mapped[Decimal | None] = mapped_column(Numeric(20, 2))  # VND
    company_type: Mapped[str | None] = mapped_column(String(100))
    legal_representative: Mapped[str | None] = mapped_column(String(255))
    tax_code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    cif_code: Mapped[str | None] = mapped_column(String(50), unique=True)
    business_address: Mapped[str | None] = mapped_column(Text)
    industry: Mapped[str | None] = mapped_column(String(255))
    established_date: Mapped[date | None] = mapped_column(Date)

    applications: Mapped[list[CreditApplication]] = relationship(  # noqa: F821
        back_populates="company", lazy="raise"
    )
