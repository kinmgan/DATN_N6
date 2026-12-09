from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.api.schemas import ORMModel
from app.core.enums import (
    FeedbackReason,
    RatingEnum,
    RunStatus,
    TerminationReason,
    TurnStatus,
)
from app.modules.investigation.dtos.investigation import EnrichedEvidenceOut


class ThreadCreate(BaseModel):
    title: str | None = Field(default=None, max_length=500)
    initial_query: str | None = Field(default=None, max_length=10000)


class ThreadUpdate(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)


class TurnCreate(BaseModel):
    query: str = Field(..., min_length=1, max_length=10000)


class ThreadOut(ORMModel):
    thread_id: uuid.UUID
    workspace_id: uuid.UUID
    title: str | None
    created_at: datetime
    updated_at: datetime


class BookmarkOut(ORMModel):
    bookmark_id: uuid.UUID
    user_id: uuid.UUID
    turn_id: uuid.UUID
    note: str | None
    created_at: datetime


class WorkspaceBookmarkOut(ORMModel):
    bookmark_id: uuid.UUID
    turn_id: uuid.UUID
    thread_id: uuid.UUID
    thread_title: str | None
    user_query: str
    final_answer: str | None
    note: str | None
    created_at: datetime


class BookmarkCreate(BaseModel):
    note: str | None = Field(default=None, max_length=5000)


class FeedbackOut(ORMModel):
    feedback_id: uuid.UUID
    user_id: uuid.UUID
    turn_id: uuid.UUID
    rating: RatingEnum
    reasons: list[FeedbackReason]
    comment: str | None
    created_at: datetime


class FeedbackCreate(BaseModel):
    rating: RatingEnum
    reasons: list[FeedbackReason] = Field(default_factory=list)
    comment: str | None = Field(default=None, max_length=5000)


class TurnOut(ORMModel):
    turn_id: uuid.UUID
    thread_id: uuid.UUID
    user_id: uuid.UUID
    investigation_run_id: uuid.UUID | None
    user_query: str
    final_answer: str | None
    status: TurnStatus
    created_at: datetime
    run_status: RunStatus | None = None
    termination_reason: TerminationReason | None = None
    iteration_steps: int | None = None
    can_resume: bool = False
    evidences: list[EnrichedEvidenceOut] = Field(default_factory=list)
    bookmark: BookmarkOut | None = None
    feedback: FeedbackOut | None = None


class ThreadDetailOut(ThreadOut):
    turns: list[TurnOut] = Field(default_factory=list)
