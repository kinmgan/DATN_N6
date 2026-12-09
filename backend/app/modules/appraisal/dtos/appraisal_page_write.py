"""DTO ghi trang thẩm định của chuyên viên (mục 1.1 của kế hoạch)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, Field, StringConstraints

from app.core.enums import FeedbackReason
from app.modules.appraisal.dtos.appraisal_page import DisabledInfo


class SavePageIn(BaseModel):
    base_version_no: int = Field(ge=1)
    doc: dict[str, Any]


class SavePageOut(BaseModel):
    version_no: int
    doc: dict[str, Any]
    conflict_block_ids: list[str] = Field(default_factory=list)
    changed_block_ids: list[str] = Field(default_factory=list)


class GenerateIn(BaseModel):
    """`hint` bỏ trống/null = giữ chỉ dẫn cũ; chuỗi rỗng = bỏ chỉ dẫn."""

    hint: str | None = Field(default=None, max_length=2000)


class GenerateOut(BaseModel):
    section_id: uuid.UUID
    accepted: bool = True


class RefreshOut(BaseModel):
    accepted: list[uuid.UUID] = Field(default_factory=list)
    skipped: list[uuid.UUID] = Field(default_factory=list)


class DisableIn(BaseModel):
    reasons: list[FeedbackReason] = Field(min_length=1)
    comment: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


class EnableIn(BaseModel):
    comment: str | None = Field(default=None, max_length=5000)


class FieldStateOut(BaseModel):
    field_id: uuid.UUID
    disabled: DisabledInfo | None = None


class HistoryEventOut(BaseModel):
    event_id: uuid.UUID
    page_id: uuid.UUID
    block_id: str
    field_id: uuid.UUID | None = None
    actor_type: str
    user_id: uuid.UUID | None = None
    user_name: str | None = None
    action: str
    generation_id: uuid.UUID | None = None
    page_version_id: uuid.UUID | None = None
    content: dict[str, Any] | None = None
    reasons: list[FeedbackReason] | None = None
    comment: str | None = None
    created_at: datetime
