from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from app.api.schemas import ORMModel
from app.core.enums import ApplicationStatus


class CompanyOut(ORMModel):
    company_id: uuid.UUID
    company_name: str
    charter_capital: Decimal | None
    company_type: str | None
    legal_representative: str | None
    tax_code: str
    cif_code: str | None
    business_address: str | None
    industry: str | None
    established_date: date | None


class CreditApplicationOut(ORMModel):
    application_id: uuid.UUID
    company_id: uuid.UUID
    requested_amount: Decimal
    currency: str
    loan_term_months: int
    loan_purpose: str | None
    status: ApplicationStatus
    onboard_at: datetime
    facility_type: str
    has_collateral: bool
