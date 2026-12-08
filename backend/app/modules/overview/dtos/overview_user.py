"""DTO trang Overview phía chuyên viên."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.api.schemas import ORMModel
from app.core.enums import RunStatus, TerminationReason, TurnStatus
from app.modules.investigation.dtos.investigation import EnrichedEvidenceOut
from app.modules.overview.dtos.overview_admin import SectionStyle, SectionWidth


class OverviewResultOut(ORMModel):
    """Kết quả mới nhất của một section (lấy từ InteractionTurn + InvestigationRun)."""

    turn_id: uuid.UUID
    thread_id: uuid.UUID
    status: TurnStatus
    is_stuck: bool = False  # turn PROCESSING quá hạn: giao diện hiển thị "Lỗi, thử lại"
    answer: str | None = None
    run_status: RunStatus | None = None
    termination_reason: TerminationReason | None = None
    evidences: list[EnrichedEvidenceOut] = Field(default_factory=list)
    generated_at: datetime
    is_stale: bool = False  # True khi tài liệu đã xử lý của workspace thay đổi sau lần sinh


class OverviewSectionOut(ORMModel):
    section_id: uuid.UUID
    title: str
    width: SectionWidth
    style: SectionStyle
    icon: str | None = None
    position: int
    result: OverviewResultOut | None = None


class OverviewOut(BaseModel):
    template_id: uuid.UUID | None = None
    template_name: str | None = None
    sections: list[OverviewSectionOut] = Field(default_factory=list)
    has_active_template: bool = False
    needs_generation: bool = False  # có template active nhưng workspace chưa có kết quả nào
    is_generating: bool = False  # có section đang PROCESSING (chưa quá hạn)


class GenerateOverviewIn(BaseModel):
    section_ids: list[uuid.UUID] | None = None  # None/rỗng = tất cả section active


class GenerateOverviewOut(BaseModel):
    accepted_section_ids: list[uuid.UUID] = Field(default_factory=list)
    skipped_section_ids: list[uuid.UUID] = Field(default_factory=list)  # đang PROCESSING, không tạo turn chồng
