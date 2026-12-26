"""DTO ghi trang thẩm định của chuyên viên (mục 1.1 của kế hoạch)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.core.enums import FeedbackReason
from app.modules.appraisal.dtos.appraisal_page import DisabledInfo, FieldOverrideInfo


class SavePageIn(BaseModel):
    """`base_version_no`: phiên bản của nội dung đang soạn.

    `resolutions` (block_id -> bản được chọn) chỉ có hiệu lực với đúng nội dung người lưu đã xem, tức phiên bản
    `resolved_version_no` mà lần lưu trước trả về kèm danh sách xung đột.
    """

    base_version_no: int = Field(ge=1)
    doc: dict[str, Any]
    resolutions: dict[str, Literal["MINE", "THEIRS"]] = Field(default_factory=dict)
    resolved_version_no: int | None = Field(default=None, ge=1)


class ConflictOut(BaseModel):
    block_id: str
    mine: dict[str, Any]
    theirs: dict[str, Any] | None = None  # null: bên kia đã xóa khối
    theirs_user_id: uuid.UUID | None = None
    theirs_user_name: str | None = None
    theirs_at: datetime | None = None


class SavePageOut(BaseModel):
    """`saved = False`: có khối xung đột, CHƯA ghi gì; `version_no`/`doc` là bản mới nhất trên server."""

    saved: bool = True
    version_no: int
    doc: dict[str, Any]
    conflicts: list[ConflictOut] = Field(default_factory=list)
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
    """`generation_id`: lần sinh đang hiển thị khi bấm; null khi section chưa có kết quả nào."""

    generation_id: uuid.UUID | None = None
    reasons: list[FeedbackReason] = Field(min_length=1)
    comment: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


class EnableIn(BaseModel):
    comment: str | None = Field(default=None, max_length=5000)


class FieldStateOut(BaseModel):
    field_id: uuid.UUID
    disabled: DisabledInfo | None = None


class OverrideFieldIn(BaseModel):
    """`generation_id`: lần sinh đang hiển thị; `value_text`: mức đánh giá mới hoặc null để dùng lại đánh giá AI."""

    generation_id: uuid.UUID | None = None
    value_text: str | None = Field(default=None, max_length=200)
    comment: str | None = Field(default=None, max_length=5000)


class FieldOverrideOut(BaseModel):
    field_id: uuid.UUID
    override: FieldOverrideInfo | None = None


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
