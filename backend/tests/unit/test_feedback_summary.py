"""Unit tests cho GET /audit/feedback-summary (Admin Dashboard Feedback Quality)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest

from app.api.deps import require_admin
from app.core.enums import FeedbackReason
from app.modules.audit.controllers.audit_controller import router as audit_router
from app.modules.audit.services.audit_service import AuditService


class _FakeRow:
    def __init__(self, **kwargs: Any) -> None:
        for k, v in kwargs.items():
            setattr(self, k, v)


@pytest.mark.asyncio
async def test_feedback_summary_empty():
    session = AsyncMock()
    svc = AuditService(session)
    svc._fb_repo.count_by_rating = AsyncMock(return_value={})
    svc._fb_repo.count_by_reason = AsyncMock(return_value=[])
    svc._fb_repo.list_recent_bad = AsyncMock(return_value=[])

    summary = await svc.get_feedback_summary()

    assert summary.total == 0
    assert summary.good_count == 0
    assert summary.bad_count == 0
    assert summary.good_rate == 0.0
    assert summary.top_reasons == []
    assert summary.recent_bad == []


@pytest.mark.asyncio
async def test_feedback_summary_metrics_and_top_reasons():
    session = AsyncMock()
    svc = AuditService(session)
    fb_id = uuid.uuid4()
    created_at = datetime(2026, 11, 24, 10, 30, 0, tzinfo=UTC)

    svc._fb_repo.count_by_rating = AsyncMock(return_value={"GOOD": 7, "BAD": 3})
    svc._fb_repo.count_by_reason = AsyncMock(
        return_value=[
            ("WRONG_CITATION", 3),
            ("HALLUCINATED_EVIDENCE", 2),
            ("CALCULATION_ERROR", 1),
        ]
    )
    svc._fb_repo.list_recent_bad = AsyncMock(
        return_value=[
            _FakeRow(
                feedback_id=fb_id,
                username="analyst01",
                user_query="Tính hệ số thanh toán hiện hành năm 2025",
                reasons=[FeedbackReason.WRONG_CITATION, FeedbackReason.CALCULATION_ERROR],
                comment="Trích nhầm trang 12 thay vì trang 15",
                created_at=created_at,
            )
        ]
    )

    summary = await svc.get_feedback_summary()

    assert summary.total == 10
    assert summary.good_count == 7
    assert summary.bad_count == 3
    assert summary.good_rate == 70.0
    assert len(summary.top_reasons) == 3
    assert summary.top_reasons[0].reason == "WRONG_CITATION"
    assert summary.top_reasons[0].count == 3
    assert len(summary.recent_bad) == 1
    assert summary.recent_bad[0].feedback_id == fb_id
    assert summary.recent_bad[0].username == "analyst01"
    assert summary.recent_bad[0].reasons == ["WRONG_CITATION", "CALCULATION_ERROR"]
    assert summary.recent_bad[0].comment == "Trích nhầm trang 12 thay vì trang 15"


def test_feedback_summary_route_registered_and_requires_admin():
    paths = [route.path for route in audit_router.routes]
    assert "/audit/feedback-summary" in paths
    dep_calls = [dep.dependency for dep in audit_router.dependencies]
    assert require_admin in dep_calls
