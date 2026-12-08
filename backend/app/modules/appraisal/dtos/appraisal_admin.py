"""DTO quản lý template thẩm định và catalog (Admin)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.api.schemas import ORMModel
from app.modules.appraisal.enums import (
    FIELD_CODE_PATTERN,
    AppraisalDataType,
    AppraisalLayout,
    AppraisalShowCondition,
    AppraisalSourceType,
)

NAME_MAX = 200
TITLE_MAX = 200
CODE_MAX = 100
KEY_MAX = 100
INSTRUCTION_MAX = 4000
HINT_MAX = 1000


def _text(max_length: int):
    # Dùng constraint thay vì validator ném ValueError để handler 422 serialize sạch.
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)


NameStr = Annotated[str, _text(NAME_MAX)]
TitleStr = Annotated[str, _text(TITLE_MAX)]
CodeStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=CODE_MAX, pattern=FIELD_CODE_PATTERN)]


# ── Catalog ──────────────────────────────────────────────────────────────────


class SourceKeyOut(BaseModel):
    key: str
    group: str
    label: str
    layout: str
    data_type: str
    list_root: str | None = None


class FormulaKeyOut(BaseModel):
    key: str
    label: str
    expression: str
    source_field_codes: list[str]
    data_type: str
    requires_previous_period: bool = False


class DataTypeOut(BaseModel):
    key: str
    label: str


class AppraisalCatalogOut(BaseModel):
    source_keys: list[SourceKeyOut]
    formula_keys: list[FormulaKeyOut]
    data_types: list[DataTypeOut]


# ── Template ─────────────────────────────────────────────────────────────────


class TemplateCreate(BaseModel):
    name: NameStr
    description: str | None = None
    clone_from: uuid.UUID | None = None


class TemplateUpdate(BaseModel):
    name: NameStr | None = None
    description: str | None = None


class TemplateOut(ORMModel):
    template_id: uuid.UUID
    name: str
    description: str | None
    is_active: bool
    page_count: int = 0
    section_count: int = 0
    created_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


# ── Page ─────────────────────────────────────────────────────────────────────


class PageCreate(BaseModel):
    title: TitleStr
    show_condition: AppraisalShowCondition | None = None


class PageUpdate(BaseModel):
    title: TitleStr | None = None
    show_condition: AppraisalShowCondition | None = None


class PageReorder(BaseModel):
    page_ids: list[uuid.UUID]


class PageOut(ORMModel):
    page_id: uuid.UUID
    template_id: uuid.UUID
    title: str
    position: int
    show_condition: str | None
    created_at: datetime
    updated_at: datetime


# ── Section ──────────────────────────────────────────────────────────────────


class SectionCreate(BaseModel):
    title: TitleStr
    layout: AppraisalLayout
    instruction: str | None = Field(default=None, max_length=INSTRUCTION_MAX)


class SectionUpdate(BaseModel):
    title: TitleStr | None = None
    layout: AppraisalLayout | None = None
    instruction: str | None = Field(default=None, max_length=INSTRUCTION_MAX)


class SectionReorder(BaseModel):
    section_ids: list[uuid.UUID]


class SectionOut(ORMModel):
    section_id: uuid.UUID
    page_id: uuid.UUID
    title: str
    layout: str
    instruction: str | None
    position: int
    created_at: datetime
    updated_at: datetime


# ── Field ────────────────────────────────────────────────────────────────────


class FieldCreate(BaseModel):
    code: CodeStr
    name: TitleStr
    source_type: AppraisalSourceType
    data_type: AppraisalDataType
    options: list[str] | None = None
    hint: str | None = Field(default=None, max_length=HINT_MAX)
    source_key: str | None = Field(default=None, max_length=KEY_MAX)
    formula_key: str | None = Field(default=None, max_length=KEY_MAX)


class FieldUpdate(BaseModel):
    code: CodeStr | None = None
    name: TitleStr | None = None
    source_type: AppraisalSourceType | None = None
    data_type: AppraisalDataType | None = None
    options: list[str] | None = None
    hint: str | None = Field(default=None, max_length=HINT_MAX)
    source_key: str | None = Field(default=None, max_length=KEY_MAX)
    formula_key: str | None = Field(default=None, max_length=KEY_MAX)


class FieldReorder(BaseModel):
    field_ids: list[uuid.UUID]


class FieldOut(ORMModel):
    field_id: uuid.UUID
    section_id: uuid.UUID
    code: str
    name: str
    source_type: str
    data_type: str
    options: list[str] | None
    hint: str | None
    source_key: str | None
    formula_key: str | None
    position: int
    created_at: datetime
    updated_at: datetime


# ── Tree Detail ──────────────────────────────────────────────────────────────


class SectionDetailOut(SectionOut):
    fields: list[FieldOut] = []


class PageDetailOut(PageOut):
    sections: list[SectionDetailOut] = []


class TemplateDetailOut(TemplateOut):
    pages: list[PageDetailOut] = []

