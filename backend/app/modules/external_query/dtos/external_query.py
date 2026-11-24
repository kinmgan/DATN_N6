from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field

from app.api.schemas import ORMModel
from app.core.enums import SourceSystemStatus


class ExternalSourceSystemOut(ORMModel):
    external_source_system_id: uuid.UUID
    system_name: str
    system_code: str
    description: str | None
    status: SourceSystemStatus


class ExternalQueryRecordOut(ORMModel):
    record_id: uuid.UUID
    workspace_id: uuid.UUID
    external_source_system_id: uuid.UUID
    user_id: uuid.UUID | None
    run_id: uuid.UUID | None
    lookup_key: str
    response_result: Any | None
    response_status: str | None
    queried_at: datetime
    start_date: date | None
    end_date: date | None


class WorkspaceExternalContextOut(BaseModel):
    workspace_id: uuid.UUID
    application_id: uuid.UUID
    company_id: uuid.UUID
    company_name: str
    tax_code: str
    cif_code: str | None = None
    legal_representative: str | None = None
    requested_amount: Decimal | None = None
    facility_type: str | None = None


class CicDirectQueryRequest(BaseModel):
    tax_code: str | None = Field(default=None, max_length=50)


class T24DirectQueryRequest(BaseModel):
    cif_code: str | None = Field(default=None, max_length=50)
    start_date: date | None = None
    end_date: date | None = None


class DirectCicQueryOut(BaseModel):
    record_id: uuid.UUID
    workspace_id: uuid.UUID
    system_code: str = "CIC"
    lookup_key: str
    workspace_tax_code: str
    workspace_company_name: str
    queried_at: datetime
    response_status: str
    identity_mismatch_warning: bool = False
    warning_message: str | None = None
    report: dict[str, Any] | None = None


class DirectT24QueryOut(BaseModel):
    record_id: uuid.UUID
    workspace_id: uuid.UUID
    system_code: str = "T24"
    lookup_key: str
    workspace_cif_code: str | None = None
    workspace_company_name: str
    start_date: date | None = None
    end_date: date | None = None
    queried_at: datetime
    response_status: str
    identity_mismatch_warning: bool = False
    warning_message: str | None = None
    summary: dict[str, Any] = Field(default_factory=dict)
    accounts: list[dict[str, Any]] = Field(default_factory=list)


class ExternalQueryRecordDetailOut(ORMModel):
    record_id: uuid.UUID
    workspace_id: uuid.UUID
    system_code: str
    system_name: str
    user_id: uuid.UUID | None = None
    run_id: uuid.UUID | None = None
    initiated_by: str  # "ANALYST" | "AI_AGENT"
    lookup_key: str
    response_status: str | None = None
    response_result: Any | None = None
    queried_at: datetime
    start_date: date | None = None
    end_date: date | None = None

