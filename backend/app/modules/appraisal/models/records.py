"""Bản ghi theo hồ sơ (bảng 6-9 của đặc tả mục 4): CHỈ THÊM DÒNG.

Trigger ở migration 0009 chặn UPDATE, DELETE, TRUNCATE. Khóa ngoại không CASCADE: dòng cha (workspace, turn,
evidence, field...) không được xóa khi đã có bản ghi trỏ tới.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import FeedbackReason
from app.infrastructure.database import Base, pg_enum
from app.modules.appraisal.enums import PERIOD_PATTERN, AppraisalAction, AppraisalActorType
from app.modules.appraisal.models.template import in_check


class AppraisalGeneration(Base):
    """Bảng `appraisal_generations` - Một lần sinh một section cho một hồ sơ.

    Không có cột trạng thái: đang sinh / xong / lỗi suy ra lúc đọc từ turn và run.
    `turn_id` trống khi section không cần AI (chỉ SYSTEM/FORMULA); `requested_by` trống = hệ thống tự sinh.
    `fields_used`: ảnh chụp định nghĩa field lúc sinh. `system_flags`: nhãn do đường code biết trước khi ghi dòng.
    """

    __tablename__ = "appraisal_generations"
    __table_args__ = (
        Index("idx_appraisal_generations_ws_section", "workspace_id", "section_id", text("created_at DESC")),
    )

    generation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.workspace_id"), nullable=False
    )
    section_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("appraisal_sections.section_id"), nullable=False
    )
    turn_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("interaction_turns.turn_id"), unique=True
    )
    requested_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.user_id"))
    hint: Mapped[str | None] = mapped_column(Text)  # chỉ dẫn của chuyên viên khi sinh lại
    fields_used: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    source_fingerprint: Mapped[str | None] = mapped_column(String(64))
    system_flags: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))


class AppraisalFieldValue(Base):
    """Bảng `appraisal_field_values` - Một ô giá trị trong một lần sinh.

    `period` chỉ cho section PERIOD, `row_index` chỉ cho LIST. `evidence_id` trỏ về evidence của chính ô do AI
    điền; trống với field SYSTEM, khi không tìm thấy, hoặc khi citation bị loại. FORMULA/COMMENTARY không có dòng.
    """

    __tablename__ = "appraisal_field_values"
    __table_args__ = (
        CheckConstraint(f"period IS NULL OR period ~ '{PERIOD_PATTERN}'", name="ck_appraisal_field_values_period"),
        CheckConstraint("row_index IS NULL OR row_index >= 0", name="ck_appraisal_field_values_row_index"),
        Index("idx_appraisal_field_values_generation", "generation_id"),
    )

    value_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    generation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("appraisal_generations.generation_id"), nullable=False
    )
    field_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("appraisal_fields.field_id"), nullable=False
    )
    period: Mapped[str | None] = mapped_column(String(10))
    row_index: Mapped[int | None] = mapped_column(Integer)
    value_text: Mapped[str | None] = mapped_column(Text)
    value_number: Mapped[Decimal | None] = mapped_column(Numeric)
    evidence_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evidences.evidence_id")
    )
    flags: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )


class AppraisalPageVersion(Base):
    """Bảng `appraisal_page_versions` - Một lần lưu một trang của hồ sơ (tài liệu TipTap trong `doc`).

    `base_version_no`: bản người lưu đã mở để sửa (dùng để gộp). `saved_by` trống = hệ thống tạo (phiên bản 1).
    """

    __tablename__ = "appraisal_page_versions"
    __table_args__ = (
        CheckConstraint("version_no >= 1", name="ck_appraisal_page_versions_version_no"),
        Index(
            "uq_appraisal_page_versions_no", "workspace_id", "page_id", "version_no", unique=True
        ),
    )

    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.workspace_id"), nullable=False
    )
    page_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("appraisal_pages.page_id"), nullable=False
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    doc: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    base_version_no: Mapped[int | None] = mapped_column(Integer)
    saved_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.user_id"))
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))


class AppraisalBlockEvent(Base):
    """Bảng `appraisal_block_events` - Một thao tác trên một khối (nhật ký của trang thẩm định).

    `block_id`: khối AI dùng section_id, khối người dùng dùng blockId trong `doc`. `field_id` chỉ khi vô hiệu hóa /
    bật lại một field. Thao tác AI có `generation_id`; thao tác lưu trang có `page_version_id`. Vô hiệu hóa/bật lại
    có `generation_id` của lần sinh đang hiển thị, trống nếu section chưa sinh (áp dụng cho mọi lần sinh sau).
    """

    __tablename__ = "appraisal_block_events"
    __table_args__ = (
        CheckConstraint(in_check("actor_type", AppraisalActorType), name="ck_appraisal_block_events_actor_type"),
        CheckConstraint(in_check("action", AppraisalAction), name="ck_appraisal_block_events_action"),
        CheckConstraint(
            "actor_type <> 'USER' OR user_id IS NOT NULL", name="ck_appraisal_block_events_user_actor"
        ),
        Index("idx_appraisal_block_events_page", "workspace_id", "page_id", text("created_at DESC")),
        Index(
            "idx_appraisal_block_events_field",
            "workspace_id",
            "field_id",
            text("created_at DESC"),
            postgresql_where=text("field_id IS NOT NULL"),
        ),
        Index(
            "idx_appraisal_block_events_generation",
            "generation_id",
            postgresql_where=text("generation_id IS NOT NULL"),
        ),
    )

    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.workspace_id"), nullable=False
    )
    page_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("appraisal_pages.page_id"), nullable=False
    )
    block_id: Mapped[str] = mapped_column(String(64), nullable=False)
    field_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("appraisal_fields.field_id")
    )
    actor_type: Mapped[str] = mapped_column(String(10), nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.user_id"))
    action: Mapped[str] = mapped_column(String(30), nullable=False)
    generation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("appraisal_generations.generation_id")
    )
    page_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("appraisal_page_versions.version_id")
    )
    content: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))  # nội dung khối sau khi đổi
    reasons: Mapped[list[FeedbackReason] | None] = mapped_column(
        ARRAY(pg_enum(FeedbackReason, "feedback_reason_enum"))
    )
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))
