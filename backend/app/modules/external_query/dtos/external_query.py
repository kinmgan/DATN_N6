from __future__ import annotations

import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, field_validator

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
    force_refresh: bool = Field(
        default=False,
        description="True = bắt buộc gọi trực tiếp hệ thống CIC lấy dữ liệu mới nhất",
    )

    @field_validator("tax_code")
    @classmethod
    def _validate_tax_code(cls, v: str | None) -> str | None:
        """MST Việt Nam: 10 chữ số, hoặc 13 chữ số (đơn vị phụ thuộc, dạng 0101234567-001). Trống -> dùng MST của workspace."""
        if v is None:
            return None
        v = v.strip()
        if not v:
            return None
        if not re.fullmatch(r"\d{10}(-?\d{3})?", v):
            raise ValueError("Mã số thuế phải gồm 10 hoặc 13 chữ số")
        return v


class T24DirectQueryRequest(BaseModel):
    cif_code: str | None = Field(default=None, max_length=50)
    start_date: date | None = None
    end_date: date | None = None
    force_refresh: bool = Field(
        default=False,
        description="True = bắt buộc gọi trực tiếp Core Banking T24 lấy dữ liệu mới nhất",
    )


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
    # True = đọc từ bản lưu sẵn trong DB; False = vừa gọi live từ Gateway.
    is_cached: bool = False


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
    is_cached: bool = False


class WorkspaceLatestExternalQueriesOut(BaseModel):
    workspace_id: uuid.UUID
    cic: DirectCicQueryOut | None = None
    t24: DirectT24QueryOut | None = None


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

