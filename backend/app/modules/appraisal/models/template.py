"""Cấu trúc template do Admin quản lý: template -> page -> section -> field (bảng 1-4 của đặc tả mục 4).

Sửa tại chỗ, giữ nguyên ID. Đã được tham chiếu (lần sinh, giá trị, sự kiện) thì chỉ xóa mềm (`deleted_at`);
khóa ngoại từ bảng 5-9 chặn xóa thật. Xóa thật trong cấu trúc thì CASCADE xuống cấp dưới.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base
from app.modules.appraisal.enums import (
    FIELD_CODE_PATTERN,
    AppraisalDataType,
    AppraisalLayout,
    AppraisalShowCondition,
    AppraisalSourceType,
)


def in_check(column: str, enum_cls: type) -> str:
    values = ", ".join(f"'{m.value}'" for m in enum_cls)
    return f"{column} IN ({values})"


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))


def _updated_at() -> Mapped[datetime]:
    # Trigger ở migration 0009 tự cập nhật; onupdate giữ ORM nhất quán.
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"), onupdate=text("now()"))


class AppraisalTemplate(Base):
    """Bảng `appraisal_templates` - Một template gồm mọi trang. Tối đa một template kích hoạt."""

    __tablename__ = "appraisal_templates"
    __table_args__ = (
        Index("uq_appraisal_templates_active", "is_active", unique=True, postgresql_where=text("is_active")),
        CheckConstraint("NOT (is_active AND deleted_at IS NOT NULL)", name="ck_appraisal_templates_active_not_deleted"),
    )

    template_id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.user_id"))
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AppraisalPage(Base):
    """Bảng `appraisal_pages` - Một trang trong template (Pháp lý, Tài chính...)."""

    __tablename__ = "appraisal_pages"
    __table_args__ = (
        CheckConstraint("position >= 0", name="ck_appraisal_pages_position"),
        CheckConstraint(
            "show_condition IS NULL OR " + in_check("show_condition", AppraisalShowCondition),
            name="ck_appraisal_pages_show_condition",
        ),
        Index("idx_appraisal_pages_template", "template_id", "position"),
    )

    page_id: Mapped[uuid.UUID] = _uuid_pk()
    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("appraisal_templates.template_id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    show_condition: Mapped[str | None] = mapped_column(String(30))
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AppraisalSection(Base):
    """Bảng `appraisal_sections` - Một section (khối AI). Đơn vị sinh: 1 lần sinh = 1 section = tối đa 1 turn."""

    __tablename__ = "appraisal_sections"
    __table_args__ = (
        CheckConstraint("position >= 0", name="ck_appraisal_sections_position"),
        CheckConstraint(in_check("layout", AppraisalLayout), name="ck_appraisal_sections_layout"),
        Index("idx_appraisal_sections_page", "page_id", "position"),
    )

    section_id: Mapped[uuid.UUID] = _uuid_pk()
    page_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("appraisal_pages.page_id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    layout: Mapped[str] = mapped_column(String(10), nullable=False)
    instruction: Mapped[str | None] = mapped_column(Text)  # mô tả thêm cho AI
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AppraisalField(Base):
    """Bảng `appraisal_fields` - Một chỉ tiêu trong section.

    `source_key` chỉ cho `SYSTEM`, `formula_key` chỉ cho `FORMULA` (CHECK); danh sách hợp lệ nằm trong code.
    Mỗi section có đúng một field `COMMENTARY`, do service tạo cùng section.
    """

    __tablename__ = "appraisal_fields"
    __table_args__ = (
        CheckConstraint("position >= 0", name="ck_appraisal_fields_position"),
        CheckConstraint(in_check("source_type", AppraisalSourceType), name="ck_appraisal_fields_source_type"),
        CheckConstraint(in_check("data_type", AppraisalDataType), name="ck_appraisal_fields_data_type"),
        CheckConstraint(f"code ~ '{FIELD_CODE_PATTERN}'", name="ck_appraisal_fields_code"),
        CheckConstraint(
            "(source_type = 'SYSTEM') = (source_key IS NOT NULL)", name="ck_appraisal_fields_source_key"
        ),
        CheckConstraint(
            "(source_type = 'FORMULA') = (formula_key IS NOT NULL)", name="ck_appraisal_fields_formula_key"
        ),
        CheckConstraint(
            "(data_type = 'CHOICE') = (options IS NOT NULL)", name="ck_appraisal_fields_options"
        ),
        Index("idx_appraisal_fields_section", "section_id", "position"),
        # Mã field duy nhất trong section (bỏ qua field đã xóa mềm: xóa rồi thêm lại cùng mã là field khác)
        Index(
            "uq_appraisal_fields_section_code",
            "section_id",
            "code",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "uq_appraisal_fields_section_commentary",
            "section_id",
            unique=True,
            postgresql_where=text("source_type = 'COMMENTARY'"),
        ),
    )

    field_id: Mapped[uuid.UUID] = _uuid_pk()
    section_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("appraisal_sections.section_id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False)
    data_type: Mapped[str] = mapped_column(String(20), nullable=False)
    options: Mapped[list[str] | None] = mapped_column(JSONB(none_as_null=True))
    hint: Mapped[str | None] = mapped_column(Text)
    source_key: Mapped[str | None] = mapped_column(String(100))
    formula_key: Mapped[str | None] = mapped_column(String(100))
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AppraisalWorkspaceTemplate(Base):
    """Bảng `appraisal_workspace_templates` - Hồ sơ dùng template nào (ghi khi hồ sơ READY)."""

    __tablename__ = "appraisal_workspace_templates"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.workspace_id"), primary_key=True
    )
    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("appraisal_templates.template_id"), nullable=False
    )
    created_at: Mapped[datetime] = _created_at()


__all__ = [
    "AppraisalField",
    "AppraisalPage",
    "AppraisalSection",
    "AppraisalTemplate",
    "AppraisalWorkspaceTemplate",
]
