"""DTO dữ liệu trả về từ nguồn ngoài (mô phỏng). Chỉnh theo hợp đồng API thật khi tích hợp."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class _Ext(BaseModel):
    model_config = ConfigDict(extra="allow")


class LosCompany(_Ext):
    company_name: str
    tax_code: str
    cif_code: str | None = None
    charter_capital: Decimal | None = None
    company_type: str | None = None
    legal_representative: str | None = None
    business_address: str | None = None
    industry: str | None = None
    established_date: date | None = None


class LosDocumentRef(_Ext):
    doc_title: str
    document_type: str | None = None
    source_url: str  # URL tệp ở LOS/DMS -> source_documents.source_url


class LosApplication(_Ext):
    application_id: UUID
    company: LosCompany
    requested_amount: Decimal
    currency: str = "VND"
    loan_term_months: int
    loan_purpose: str | None = None
    facility_type: str
    has_collateral: bool = False
    documents: list[LosDocumentRef] = []


class CicReport(_Ext):
    tax_code: str
    credit_score: int | None = None
    risk_group: str | None = None  # nhóm nợ 1..5
    debts: list[dict[str, Any]] = []
    as_of: date | None = None


class T24Transaction(_Ext):
    date: date
    amount: Decimal
    direction: str  # CREDIT | DEBIT
    description: str | None = None


class T24Account(_Ext):
    cif_code: str
    account_no: str
    balance: Decimal
    currency: str = "VND"
    transactions: list[T24Transaction] = []


class DmsDocument(_Ext):
    document_id: str
    application_id: UUID
    title: str
    document_type: str | None = None
    mime_type: str = "application/pdf"
    uploaded_at: datetime | None = None
