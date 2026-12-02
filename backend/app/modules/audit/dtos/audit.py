"""DTOs cho UC-04 Audit Log (Admin Portal).

Phân biệt rõ:
- AuditLogItemOut: 1 dòng bảng (KHÔNG có response_result — tránh leak dữ liệu lớn).
- AuditLogDetailOut: chi tiết 1 bản ghi (CÓ response_result + run_turn).
- AuditLogListOut: wrapper pagination.
- AuditSummaryOut: thống kê tổng hợp.
- AuditLogFilter: dependency injection query params.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import Query
from pydantic import BaseModel

# ---------------------------------------------------------------------------
# Nested refs
# ---------------------------------------------------------------------------


class AuditUserRef(BaseModel):
    user_id: uuid.UUID
    username: str
    full_name: str | None = None  # users không có cột full_name, để None nếu thiếu


class AuditWorkspaceRef(BaseModel):
    workspace_id: uuid.UUID
    application_id: uuid.UUID
    company_name: str
    tax_code: str


# ---------------------------------------------------------------------------
# List item (không có response_result)
# ---------------------------------------------------------------------------


class AuditLogItemOut(BaseModel):
    record_id: uuid.UUID
    queried_at: datetime

    # System source
    system_code: str
    system_name: str

    # Actor
    actor_type: Literal["USER", "AGENT"]
    user: AuditUserRef | None = None
    run_id: uuid.UUID | None = None

    # Context
    workspace: AuditWorkspaceRef

    # Query params
    lookup_key: str
    start_date: str | None = None   # date dạng ISO string
    end_date: str | None = None

    # Result
    response_status: str | None = None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Detail (thêm response_result + run_turn)
# ---------------------------------------------------------------------------


class AuditLogDetailOut(AuditLogItemOut):
    """Chi tiết 1 bản ghi — dùng cho endpoint GET /audit/external-queries/{record_id}."""

    response_result: Any | None = None
    # run_turn: câu hỏi chuyên viên khởi tạo InvestigationRun (từ interaction_turns.user_query)
    # None nếu run_id không có turn tương ứng (edge case agent chạy tự động không qua turn)
    run_turn: str | None = None


# ---------------------------------------------------------------------------
# Pagination wrapper
# ---------------------------------------------------------------------------


class AuditLogListOut(BaseModel):
    items: list[AuditLogItemOut]
    total: int
    offset: int
    limit: int


# ---------------------------------------------------------------------------
# Summary / stats
# ---------------------------------------------------------------------------


class AuditSummaryOut(BaseModel):
    total: int
    by_system: dict[str, int]   # {"CIC": x, "T24": y}
    by_actor: dict[str, int]    # {"USER": x, "AGENT": y}
    by_status: dict[str, int]   # {"SUCCESS": x, "FAILED": y, "TIMEOUT": z, ...}


# ---------------------------------------------------------------------------
# Feedback Quality Summary (Admin Dashboard)
# ---------------------------------------------------------------------------


class FeedbackReasonStatOut(BaseModel):
    reason: str
    count: int


class RecentBadFeedbackOut(BaseModel):
    feedback_id: uuid.UUID
    username: str
    user_query: str
    reasons: list[str]
    comment: str | None = None
    created_at: datetime


class FeedbackSummaryOut(BaseModel):
    total: int
    good_count: int
    bad_count: int
    good_rate: float
    top_reasons: list[FeedbackReasonStatOut]
    recent_bad: list[RecentBadFeedbackOut]


# ---------------------------------------------------------------------------
# Filter — FastAPI Depends injection
# ---------------------------------------------------------------------------


class AuditLogFilter:
    """Query params filter cho các endpoint audit.

    Dùng như dependency: `filter: AuditLogFilter = Depends()`.
    """

    def __init__(
        self,
        since: datetime | None = Query(None, description="Từ thời điểm (ISO 8601)"),
        until: datetime | None = Query(None, description="Đến thời điểm (ISO 8601)"),
        system_codes: list[str] | None = Query(None, alias="system_codes[]", description="Mã hệ thống, e.g. CIC, T24"),
        actor_type: Literal["USER", "AGENT"] | None = Query(None, description="Loại actor"),
        user_id: uuid.UUID | None = Query(None, description="Lọc theo user_id"),
        workspace_id: uuid.UUID | None = Query(None, description="Lọc theo workspace_id"),
        workspace_q: str | None = Query(None, description="Tìm kiếm tên/mã công ty (ILIKE)"),
        statuses: list[str] | None = Query(None, alias="statuses[]", description="Trạng thái: SUCCESS, FAILED, TIMEOUT, NOT_FOUND"),
        lookup_key: str | None = Query(None, description="Tìm kiếm lookup_key (ILIKE)"),
        run_id: uuid.UUID | None = Query(None, description="Lọc theo run_id"),
        sort: Literal["asc", "desc"] = Query("desc", description="Thứ tự sắp xếp theo queried_at"),
        offset: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=200),
    ):
        self.since = since
        self.until = until
        self.system_codes = [c.upper() for c in system_codes] if system_codes else None
        self.actor_type = actor_type
        self.user_id = user_id
        self.workspace_id = workspace_id
        self.workspace_q = workspace_q.strip() or None if workspace_q else None
        self.statuses = [s.upper() for s in statuses] if statuses else None
        self.lookup_key = lookup_key.strip() or None if lookup_key else None
        self.run_id = run_id
        self.sort = sort
        self.offset = offset
        self.limit = limit
