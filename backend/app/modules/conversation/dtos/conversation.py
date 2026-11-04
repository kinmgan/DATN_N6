from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel

from app.api.schemas import ORMModel
from app.core.enums import FeedbackReason, RatingEnum, TurnStatus


class ThreadOut(ORMModel):
    thread_id: uuid.UUID
    workspace_id: uuid.UUID
    title: str | None
    created_at: datetime
    updated_at: datetime


class TurnOut(ORMModel):
    turn_id: uuid.UUID
    thread_id: uuid.UUID
    user_id: uuid.UUID
    investigation_run_id: uuid.UUID | None
    user_query: str
    final_answer: str | None
    status: TurnStatus
    created_at: datetime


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
    note: str | None = None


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
    reasons: list[FeedbackReason] = []
    comment: str | None = None
