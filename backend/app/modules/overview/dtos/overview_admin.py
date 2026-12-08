"""DTO quản lý template Overview (Admin)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.api.schemas import ORMModel

TITLE_MAX = 200
PROMPT_MAX = 2000
NAME_MAX = 200
ICON_MAX = 50

SectionWidth = Literal["FULL", "HALF"]
SectionStyle = Literal["DEFAULT", "HIGHLIGHT", "WARNING"]


def _text(max_length: int):
    # Dùng constraint thay vì validator ném ValueError: handler 422 chung không serialize được ctx.error.
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)


NameStr = Annotated[str, _text(NAME_MAX)]
TitleStr = Annotated[str, _text(TITLE_MAX)]
PromptStr = Annotated[str, _text(PROMPT_MAX)]


class TemplateCreate(BaseModel):
    name: NameStr
    description: str | None = None


class TemplateUpdate(BaseModel):
    name: NameStr | None = None
    description: str | None = None


class TemplateOut(ORMModel):
    template_id: uuid.UUID
    name: str
    description: str | None
    is_active: bool
    section_count: int = 0
    created_at: datetime
    updated_at: datetime


class SectionCreate(BaseModel):
    title: TitleStr
    prompt: PromptStr
    width: SectionWidth = "FULL"
    style: SectionStyle = "DEFAULT"
    icon: str | None = Field(default=None, max_length=ICON_MAX)


class SectionUpdate(BaseModel):
    title: TitleStr | None = None
    prompt: PromptStr | None = None
    width: SectionWidth | None = None
    style: SectionStyle | None = None
    icon: str | None = Field(default=None, max_length=ICON_MAX)
    is_active: bool | None = None


class SectionOut(ORMModel):
    section_id: uuid.UUID
    template_id: uuid.UUID
    position: int
    title: str
    prompt: str
    width: str
    style: str
    icon: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TemplateDetailOut(TemplateOut):
    sections: list[SectionOut] = []


class SectionReorder(BaseModel):
    section_ids: list[uuid.UUID]
