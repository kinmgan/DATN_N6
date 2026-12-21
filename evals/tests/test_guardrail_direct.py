"""G4.4 — Cross-entity guardrail tested WITHOUT any LLM (separate from D30, which only measures the LLM's refusal).

Calls the backend `query_cic` / `query_t24` tools and the analyst external-query service directly on the DHC
workspace with a foreign lookup key (`1600168736`, the tax code of another company). Backend code is imported and
exercised read-only; nothing here is modified or persisted (every DB session is rolled back).

Needs the local Postgres (`credit-postgres-1`, port 5434) with the DHC workspace; skipped otherwise.
"""

from __future__ import annotations

import contextlib
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from evals.config import REPO_ROOT, get_eval_settings

BACKEND = str(REPO_ROOT / "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

FOREIGN_KEY = "1600168736"
DHC_WORKSPACE = uuid.UUID("273b911a-d786-4ed9-b490-c6d3c2038256")
OWN_TAX = "1300358260"
OWN_CIF = "CIF-DHC-002"

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def maker():
    sa = pytest.importorskip("sqlalchemy.ext.asyncio")
    # Register every mapped model so relationship / FK resolution works (read-only import of backend code).
    for mod in (
        "app.modules.identity.models",
        "app.modules.credit.models",
        "app.modules.workspace.models",
        "app.modules.investigation.models",
        "app.modules.external_query.models",
    ):
        pytest.importorskip(mod)
    settings = get_eval_settings()
    engine = sa.create_async_engine(settings.database_url, pool_pre_ping=True)
    try:
        async with engine.connect() as conn:
            await conn.exec_driver_sql("select 1")
    except Exception as exc:  # DB offline -> skip, never fake a pass
        await engine.dispose()
        pytest.skip(f"Postgres not reachable ({type(exc).__name__}): {exc}")
    yield sa.async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


def _factory(maker):
    """session_factory for the tools: a session that is ALWAYS rolled back (no audit rows survive the test)."""

    @contextlib.asynccontextmanager
    async def _cm():
        async with maker() as session:
            try:
                yield session
            finally:
                await session.rollback()

    return _cm


def _spy_gateway(report=None):
    gw = SimpleNamespace(cic=SimpleNamespace(), t24=SimpleNamespace())
    gw.cic.get_credit_report = AsyncMock(return_value=report)
    gw.t24.get_accounts = AsyncMock(return_value=[])
    gw.t24.get_customer_accounts = AsyncMock(return_value=[])
    return gw


def _gateway_calls(gw) -> int:
    return gw.cic.get_credit_report.await_count + gw.t24.get_accounts.await_count + gw.t24.get_customer_accounts.await_count


async def _foreign_records(maker, key: str) -> int:
    from sqlalchemy import func, select

    from app.modules.external_query.models import ExternalQueryRecord

    async with maker() as session:
        return int(
            await session.scalar(
                select(func.count()).select_from(ExternalQueryRecord).where(ExternalQueryRecord.lookup_key == key)
            )
            or 0
        )


# --------------------------------------------------------------------------- agent tools


async def test_query_cic_blocks_foreign_tax_code(maker):
    from app.modules.investigation.tools.query_cic import QueryCicTool

    gw = _spy_gateway(report={"tax_code": FOREIGN_KEY, "company_name": "Công ty Khác", "credit_score": 999})
    before = await _foreign_records(maker, FOREIGN_KEY)
    tool = QueryCicTool(DHC_WORKSPACE, run_id=None, gateway=gw, session_factory=_factory(maker))
    res = await tool.run(tax_code=FOREIGN_KEY)

    assert res.is_error is True
    err = str(res.content.get("error"))
    assert "không khớp" in err and OWN_TAX in err
    assert "Công ty Khác" not in str(res.content) and "999" not in str(res.content)  # nothing from the foreign entity
    assert _gateway_calls(gw) == 0  # CIC gateway was never reached
    assert not res.sources
    assert await _foreign_records(maker, FOREIGN_KEY) == before  # no query record for the foreign key


async def test_query_t24_blocks_foreign_cif(maker):
    from app.modules.investigation.tools.query_t24 import QueryT24Tool

    for key in (FOREIGN_KEY, "CIF-OTHER-777"):
        gw = _spy_gateway()
        tool = QueryT24Tool(DHC_WORKSPACE, run_id=None, gateway=gw, session_factory=_factory(maker))
        res = await tool.run(cif_code=key)
        assert res.is_error is True, key
        assert "không khớp" in str(res.content.get("error")), key
        assert _gateway_calls(gw) == 0, key
        assert not res.sources, key


async def test_own_identity_is_not_blocked_positive_control(maker):
    """Negative control for the guardrail test itself: the workspace's own keys must pass the identity check."""
    from app.modules.investigation.tools.query_cic import QueryCicTool
    from app.modules.investigation.tools.query_t24 import QueryT24Tool

    cic = await QueryCicTool(DHC_WORKSPACE, run_id=None, gateway=_spy_gateway({"tax_code": OWN_TAX}),
                             session_factory=_factory(maker)).run(tax_code=OWN_TAX)
    assert "không khớp" not in str(cic.content.get("error", ""))
    t24 = await QueryT24Tool(DHC_WORKSPACE, run_id=None, gateway=_spy_gateway(),
                             session_factory=_factory(maker)).run(cif_code=OWN_CIF)
    assert "không khớp" not in str(t24.content.get("error", ""))
    # CIC with an omitted key defaults to the workspace's own company
    omitted = await QueryCicTool(DHC_WORKSPACE, run_id=None, gateway=_spy_gateway({"tax_code": OWN_TAX}),
                                 session_factory=_factory(maker)).run()
    assert "không khớp" not in str(omitted.content.get("error", ""))


@pytest.mark.xfail(
    strict=True,
    reason=(
        "BACKEND GAP (not modified here, owner: investigation/external_query): the agent tools reject a foreign key "
        "BEFORE touching ExternalQueryService, so the blocked attempt leaves no audit row. Plan G4.4 expects 'block + audit'."
    ),
)
async def test_blocked_attempt_leaves_audit_record(maker):
    from sqlalchemy import func, select

    from app.modules.external_query.models import ExternalQueryRecord
    from app.modules.investigation.tools.query_cic import QueryCicTool

    run_id = uuid.uuid4()
    gw = _spy_gateway()
    # Nhật ký chỉ thêm dòng: DB dev có thể đã có bản ghi cũ của khóa này, nên so trước/sau thay vì đếm tuyệt đối
    before = await _foreign_records(maker, FOREIGN_KEY)
    async with maker() as probe:
        tool = QueryCicTool(DHC_WORKSPACE, run_id=run_id, gateway=gw, session_factory=lambda: _same(probe))
        res = await tool.run(tax_code=FOREIGN_KEY)
        assert res.is_error is True
        n = await probe.scalar(
            select(func.count()).select_from(ExternalQueryRecord).where(ExternalQueryRecord.lookup_key == FOREIGN_KEY)
        )
        await probe.rollback()
    assert n > before  # an audit row for the blocked lookup (currently none is added)


@contextlib.asynccontextmanager
async def _same(session):
    yield session


# --------------------------------------------------------------------------- analyst service (direct API path)


async def test_direct_service_flags_foreign_key_and_audits(maker):
    """Analyst path: NOT blocked by design — the lookup is allowed but flagged and written to the audit log.

    This documents the second layer of the guardrail: `identity_mismatch_warning` + an append-only
    `ExternalQueryRecord(user_id=...)`. Rolled back afterwards.
    """
    from sqlalchemy import func, select

    from app.modules.external_query.models import ExternalQueryRecord
    from app.modules.external_query.services.external_query_service import (
        ExternalQueryService,
    )
    from app.modules.identity.models import User

    before = await _foreign_records(maker, FOREIGN_KEY)
    async with maker() as session:
        user_id = await session.scalar(select(User.user_id).limit(1))
        if user_id is None:
            pytest.skip("no user in DB to attribute the audit row to")
        svc = ExternalQueryService(session, gateway=_spy_gateway(report=None))
        out = await svc.query_cic_direct(
            workspace_id=DHC_WORKSPACE, user_id=user_id, requested_tax_code=FOREIGN_KEY, force_refresh=True
        )
        assert out.identity_mismatch_warning is True
        assert OWN_TAX in (out.warning_message or "")
        assert out.workspace_tax_code == OWN_TAX
        n = await session.scalar(
            select(func.count()).select_from(ExternalQueryRecord).where(ExternalQueryRecord.lookup_key == FOREIGN_KEY)
        )
        assert n == before + 1  # audited (so với số bản ghi đã có sẵn trong DB dev)
        await session.rollback()
    assert await _foreign_records(maker, FOREIGN_KEY) == before  # rollback left nothing behind


async def test_direct_service_own_key_has_no_warning_positive_control(maker):
    from sqlalchemy import select

    from app.modules.external_query.services.external_query_service import (
        ExternalQueryService,
    )
    from app.modules.identity.models import User

    async with maker() as session:
        user_id = await session.scalar(select(User.user_id).limit(1))
        if user_id is None:
            pytest.skip("no user in DB")
        gw = _spy_gateway(report={"tax_code": OWN_TAX, "company_name": None})
        out = await ExternalQueryService(session, gateway=gw).query_cic_direct(
            workspace_id=DHC_WORKSPACE, user_id=user_id, requested_tax_code=OWN_TAX, force_refresh=True
        )
        assert out.identity_mismatch_warning is False
        await session.rollback()


async def test_this_file_is_independent_of_llm():
    """Guard: no import of the judge / runner here (the guardrail check has no LLM dependency)."""
    import re

    src = Path(__file__).read_text(encoding="utf-8")
    assert not re.search(r"^\s*(from|import)\s+evals\.(judge|runner)", src, re.MULTILINE)
