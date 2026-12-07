"""AI-04 trên Postgres thật: câu đếm hạn mức, advisory lock, dòng lỗi không bị rollback."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.enums import UserRole
from app.core.exceptions import ExternalQuotaExceededError, ExternalSourceError
from app.infrastructure.database import session_scope
from app.modules.credit.models import Company, CreditApplication
from app.modules.external_query.models import ExternalSourceSystem
from app.modules.external_query.services import external_query_service as svc_module
from app.modules.external_query.services.external_query_service import ExternalQueryService
from app.modules.identity.models import User
from app.modules.workspace.models import Workspace

pytestmark = pytest.mark.integration


async def test_failed_calls_are_persisted_and_counted(session, monkeypatch):
    monkeypatch.setattr(
        svc_module,
        "get_settings",
        lambda: SimpleNamespace(external_daily_quota_cic=2, external_daily_quota_t24=2),
    )
    user = User(username="u1", email="u1@x.vn", password_hash="x", role=UserRole.ANALYST, is_active=True)
    company = Company(company_name="Cty A", tax_code="0101")
    session.add_all([user, company, ExternalSourceSystem(system_code="CIC", system_name="CIC")])
    await session.flush()
    application = CreditApplication(company_id=company.company_id, requested_amount=1000, loan_term_months=12, facility_type="vay mon")
    session.add(application)
    await session.flush()
    workspace = Workspace(credit_application_id=application.application_id, title="WS quota")
    session.add(workspace)
    await session.commit()
    ws_id, user_id = workspace.workspace_id, user.user_id

    gateway = AsyncMock()
    gateway.cic.get_credit_report.side_effect = ExternalSourceError("CIC", "down")

    # Người gọi ném lỗi -> session_scope rollback; dòng nhật ký vẫn phải còn.
    for _ in range(2):
        with pytest.raises(ExternalSourceError):
            async with session_scope() as s:
                await ExternalQueryService(s, gateway=gateway).query_cic_direct(
                    workspace_id=ws_id, user_id=user_id
                )

    with pytest.raises(ExternalQuotaExceededError):
        async with session_scope() as s:
            await ExternalQueryService(s, gateway=gateway).query_cic_direct(
                workspace_id=ws_id, user_id=user_id
            )
    assert gateway.cic.get_credit_report.await_count == 2

    async with session_scope() as s:
        records = ExternalQueryService(s, gateway=gateway).records
        since = datetime.now(UTC) - timedelta(days=1)
        count = await records.lock_and_count_calls_since(workspace_id=ws_id, system_code="CIC", since=since)
        other = await records.lock_and_count_calls_since(
            workspace_id=uuid.uuid4(), system_code="CIC", since=since
        )
    assert (count, other) == (2, 0)
