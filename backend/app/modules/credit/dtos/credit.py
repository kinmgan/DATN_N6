from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.api.schemas import ORMModel
from app.core.enums import ApplicationStatus, DocumentProcessingStatus, WorkspaceStatus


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


class ApplicationDocumentOut(BaseModel):
    doc_id: uuid.UUID
    content_id: uuid.UUID | None = None
    doc_title: str
    document_type: str | None = None
    source_url: str
    status: DocumentProcessingStatus = DocumentProcessingStatus.PENDING
    page_count: int | None = None
    error_message: str | None = None
    synced_at: datetime


class CreditApplicationListItemOut(BaseModel):
    application_id: uuid.UUID
    display_id: str
    company_id: uuid.UUID
    company_name: str
    tax_code: str
    requested_amount: Decimal
    currency: str = "VND"
    loan_term_months: int
    facility_type: str
    loan_purpose: str | None = None
    has_collateral: bool = False
    status: ApplicationStatus
    onboard_at: datetime
    workspace_id: uuid.UUID | None = None
    workspace_status: WorkspaceStatus | None = None
    assigned_analyst_id: uuid.UUID | None = None
    assigned_analyst_name: str | None = None
    total_documents: int = 0
    indexed_documents: int = 0
    failed_documents: int = 0
    pending_documents: int = 0
    processing_step: str | None = None
    processing_error: str | None = None


class CreditApplicationDetailOut(CreditApplicationListItemOut):
    company: CompanyOut
    source_document_count: int = 0
    documents: list[ApplicationDocumentOut] = Field(default_factory=list)


class CreditApplicationListResponse(BaseModel):
    items: list[CreditApplicationListItemOut]
    total: int
    offset: int
    limit: int


class ProcessApplicationRequest(BaseModel):
    analyst_id: uuid.UUID | None = None


class ProcessResultOut(BaseModel):
    """Kết quả xử lý hồ sơ (khớp Step 30: processResult(applicationStatus, savedWorkspace))."""
    application_id: uuid.UUID
    application_status: ApplicationStatus
    workspace_id: uuid.UUID
    workspace_status: WorkspaceStatus
    assigned_analyst_id: uuid.UUID | None = None
    assigned_analyst_name: str | None = None
    message: str = "Khởi tạo workspace thành công ở trạng thái CREATED, đã đẩy task cho worker."

    @property
    def status(self) -> ApplicationStatus:
        return self.application_status


class CloseApplicationRequest(BaseModel):
    reason: str | None = None


class RetryApplicationRequest(BaseModel):
    doc_id: uuid.UUID | None = None


class RetryApplicationResultOut(BaseModel):
    application_id: uuid.UUID
    workspace_id: uuid.UUID
    workspace_status: WorkspaceStatus
    message: str


class AssignAnalystRequest(BaseModel):
    analyst_id: uuid.UUID | None = None


class AssignmentResultOut(BaseModel):
    application_id: uuid.UUID
    workspace_id: uuid.UUID
    workspace_status: WorkspaceStatus
    assigned_analyst_id: uuid.UUID | None = None
    assigned_analyst_name: str | None = None
    message: str
