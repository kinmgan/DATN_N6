"""DTO đọc trang thẩm định của chuyên viên (mục 1.1 của kế hoạch)."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.api.schemas import ORMModel
from app.core.enums import FeedbackReason
from app.modules.investigation.dtos.investigation import EnrichedEvidenceOut

SectionStatus = Literal["NOT_GENERATED", "GENERATING", "FAILED", "DONE"]
SectionLabel = Literal[
    "INSUFFICIENT_EVIDENCE",
    "CIC_ID_MISMATCH",
    "EXTERNAL_UNAVAILABLE",
    "STALE",
    "TEMPLATE_CHANGED",
    "REMOVED_FROM_TEMPLATE",
    "CROSS_CHECK_ALERT",
]


class DisabledInfo(BaseModel):
    by: uuid.UUID
    by_name: str | None = None
    at: datetime
    reasons: list[FeedbackReason] = Field(default_factory=list)
    comment: str | None = None


class FieldOverrideInfo(BaseModel):
    value_text: str
    by: uuid.UUID
    by_name: str | None = None
    at: datetime
    comment: str | None = None


class SystemSourceInfo(BaseModel):
    source_key: str
    group: str  # LOS | CIC | T24
    at: datetime


class FormulaInfo(BaseModel):
    formula_key: str
    expression: str
    reason: str | None = None  # có khi không tính được
    detail: str | None = None  # chi tiết 2 vế đối chiếu & kỳ chốt (cho rule đối chiếu chéo)


class CellView(BaseModel):
    period: str | None = None
    row_index: int | None = None
    display: str | None = None
    value_text: str | None = None
    value_number: Decimal | None = None
    flags: list[str] = Field(default_factory=list)
    evidence: EnrichedEvidenceOut | None = None
    system_source: SystemSourceInfo | None = None
    formula: FormulaInfo | None = None


class FieldView(BaseModel):
    field_id: uuid.UUID
    code: str
    name: str
    source_type: str
    data_type: str
    options: list[str] | None = None
    deleted: bool = False
    disabled: DisabledInfo | None = None
    # Đang hiệu lực nhưng từng bị vô hiệu hóa ở một lần sinh trước: nhắc chuyên viên kiểm tra lại
    previously_disabled: DisabledInfo | None = None
    override: FieldOverrideInfo | None = None
    previously_overridden: FieldOverrideInfo | None = None
    cells: list[CellView] = Field(default_factory=list)


class GenerationInfo(BaseModel):
    generation_id: uuid.UUID
    created_at: datetime
    requested_by: uuid.UUID | None = None
    hint: str | None = None
    turn_id: uuid.UUID | None = None


class CommentaryView(BaseModel):
    field_id: uuid.UUID | None = None
    answer: str | None = None
    # Evidence của nhận xét, đánh số [n] theo thứ tự (không gồm evidence của ô)
    evidences: list[EnrichedEvidenceOut] = Field(default_factory=list)
    disabled: DisabledInfo | None = None
    previously_disabled: DisabledInfo | None = None


class SectionView(BaseModel):
    section_id: uuid.UUID
    title: str
    layout: str
    deleted: bool = False
    status: SectionStatus
    labels: list[SectionLabel] = Field(default_factory=list)
    generation: GenerationInfo | None = None
    periods: list[str] = Field(default_factory=list)
    row_count: int = 0
    fields: list[FieldView] = Field(default_factory=list)
    commentary: CommentaryView | None = None
    section_evidences: list[EnrichedEvidenceOut] = Field(default_factory=list)
    error: str | None = None


class PageSummary(ORMModel):
    page_id: uuid.UUID
    title: str
    position: int
    sections_total: int
    sections_by_status: dict[str, int]
    has_labels: bool


class PageDetail(BaseModel):
    page_id: uuid.UUID
    title: str
    version_no: int
    doc: dict[str, Any]
    sections: dict[str, SectionView]
    read_only: bool


# ── Luồng thẩm định (4 giai đoạn có khóa) ────────────────────────────────────

VerdictOut = Literal["PASS", "NEEDS_SUPPLEMENT", "FAIL"]
StageStatusOut = Literal["PENDING", "PASS", "NEEDS_SUPPLEMENT", "FAIL"]


class FlowVerdictItemOut(BaseModel):
    section_id: uuid.UUID
    page_id: uuid.UUID
    title: str
    status: SectionStatus
    result: VerdictOut | None  # null: section chưa sinh xong
    overridden: bool  # chuyên viên đã vô hiệu hóa mọi ô kết luận của section


class FlowStageOut(BaseModel):
    stage: int
    label: str
    status: StageStatusOut  # PENDING: còn section chưa sinh xong
    locked: bool  # giai đoạn trước chưa đạt
    page_ids: list[uuid.UUID]
    total: int
    done: int
    generating: int
    failed: int
    items: list[FlowVerdictItemOut]  # section có ô kết luận của giai đoạn


class FlowBriefOut(BaseModel):
    """Tóm tắt bối cảnh khoản vay và trạng thái bước đánh giá/kết luận để dẫn hướng chuyên viên."""

    company_name: str | None = None
    requested_amount: str | None = None
    loan_term_months: str | None = None
    loan_purpose: str | None = None
    clarification_count: int = 0
    clarification_section_id: uuid.UUID | None = None
    clarification_page_id: uuid.UUID | None = None
    assessment_section_id: uuid.UUID | None = None
    assessment_page_id: uuid.UUID | None = None
    has_conclusion: bool = False
    conclusion_decision: str | None = None


class FlowOut(BaseModel):
    stages: list[FlowStageOut]
    brief: FlowBriefOut | None = None


class GeneratePendingOut(BaseModel):
    accepted: list[uuid.UUID]
