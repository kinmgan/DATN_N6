"""Unit tests Phase 1 — Snapshot Cache, lọc ngày T24 in-memory, `GET /latest`, prefetch & get_or_fetch cho Agent.

Kế hoạch: note-local/plan/agent loop/agent-implement/phase2-enhance-and-evaluation/externalsourceSystem/
Phase 5 sẽ mở rộng file này (tool Agent, worker sync_dms).
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest

from app.core.enums import ApplicationStatus, SourceSystemStatus, WorkspaceStatus
from app.core.exceptions import ExternalSourceError
from app.modules.credit.models import Company, CreditApplication
from app.modules.external_query.controllers.external_query_controller import (
    get_latest_external_queries,
)
from app.modules.external_query.models import ExternalQueryRecord, ExternalSourceSystem
from app.modules.external_query.repositories.external_query_repository import (
    ExternalQueryRecordRepository,
)
from app.modules.external_query.services.external_query_service import (
    ExternalQueryService,
    _filter_t24_accounts_by_date,
)
from app.modules.workspace.models import Workspace

NOW = datetime(2026, 9, 30, 10, 0, tzinfo=UTC)

TAX = "0101234567"
CIF = "CIF000001"


class _Exec:
    def __init__(self, row):
        self._row = row

    def first(self):
        return self._row


def _t24_accounts() -> list[dict]:
    """1 tài khoản, 4 giao dịch rải 07/08/09-2026."""
    return [
        {
            "cif_code": CIF,
            "account_no": "ACC1",
            "balance": "1000",
            "currency": "VND",
            "credit_turnover_12m": "5000",
            "overdue_days": 0,
            "transactions": [
                {"date": "2026-07-15", "amount": "100", "direction": "CREDIT"},
                {"date": "2026-08-05", "amount": "200", "direction": "CREDIT"},
                {"date": "2026-08-20", "amount": "50", "direction": "DEBIT"},
                {"date": "2026-09-10", "amount": "300", "direction": "DEBIT"},
            ],
        }
    ]


def _make_service(*, cif: str | None = CIF, gateway=None):
    ws_id, app_id, company_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    ws = Workspace(
        workspace_id=ws_id, credit_application_id=app_id, title="W", status=WorkspaceStatus.READY, created_at=NOW
    )
    company = Company(
        company_id=company_id,
        company_name="Công ty Thép Hoà Bình",
        tax_code=TAX,
        cif_code=cif,
        legal_representative="A",
        charter_capital=Decimal("1"),
    )
    app = CreditApplication(
        application_id=app_id,
        company_id=company_id,
        requested_amount=Decimal("1000"),
        currency="VND",
        loan_term_months=12,
        facility_type="HM",
        status=ApplicationStatus.ONBOARDED,
        onboard_at=NOW,
    )
    added: list[ExternalQueryRecord] = []

    def _add(obj):
        if isinstance(obj, ExternalQueryRecord):
            obj.record_id = obj.record_id or uuid.uuid4()
            obj.queried_at = obj.queried_at or NOW
            added.append(obj)

    session = AsyncMock()
    session.execute = AsyncMock(return_value=_Exec((ws, app, company)))
    session.scalar = AsyncMock(
        return_value=ExternalSourceSystem(
            external_source_system_id=uuid.uuid4(),
            system_name="X",
            system_code="CIC",
            status=SourceSystemStatus.HEALTHY,
        )
    )
    session.add = _add
    session.flush = AsyncMock()

    gw = gateway or AsyncMock()
    if gateway is None:
        gw.cic.get_credit_report = AsyncMock(
            return_value={"tax_code": TAX, "company_name": "Công ty Thép Hoà Bình", "credit_score": 700}
        )
        gw.t24.get_accounts = AsyncMock(return_value=_t24_accounts())
    svc = ExternalQueryService(session, gateway=gw)
    return svc, ws, gw, added, session


def _record(ws_id, system: str, key: str, payload, status="SUCCESS", **kw) -> ExternalQueryRecord:
    return ExternalQueryRecord(
        record_id=uuid.uuid4(),
        workspace_id=ws_id,
        lookup_key=key,
        response_result=payload,
        response_status=status,
        queried_at=NOW,
        user_id=kw.get("user_id", uuid.uuid4()),
        run_id=kw.get("run_id"),
        start_date=kw.get("start_date"),
        end_date=kw.get("end_date"),
    )


# ---------------------------------------------------------------- lọc ngày T24


def test_filter_t24_accounts_by_date_recomputes_summary():
    accounts, summary = _filter_t24_accounts_by_date(
        _t24_accounts(), date(2026, 8, 1), date(2026, 8, 31)
    )
    assert [t["date"] for t in accounts[0]["transactions"]] == ["2026-08-05", "2026-08-20"]
    assert summary["transaction_count"] == 2
    assert Decimal(summary["total_credit_transactions"]) == Decimal("200")
    assert Decimal(summary["total_debit_transactions"]) == Decimal("50")
    # Metadata tài khoản không đổi
    assert Decimal(summary["total_balance"]) == Decimal("1000")
    assert Decimal(summary["credit_turnover_12m"]) == Decimal("5000")


def test_filter_t24_accounts_no_range_returns_full_copy_and_open_ended_ranges():
    src = _t24_accounts()
    accounts, summary = _filter_t24_accounts_by_date(src, None, None)
    assert summary["transaction_count"] == 4
    accounts[0]["transactions"].clear()
    assert len(src[0]["transactions"]) == 4  # bản sao, không đụng snapshot gốc

    _, only_start = _filter_t24_accounts_by_date(src, date(2026, 8, 20), None)
    assert only_start["transaction_count"] == 2
    _, only_end = _filter_t24_accounts_by_date(src, None, date(2026, 7, 31))
    assert only_end["transaction_count"] == 1


# ------------------------------------------------------------------ repository


@pytest.mark.asyncio
async def test_repository_get_latest_usable_record_type_guard():
    session = AsyncMock()
    repo = ExternalQueryRecordRepository(session)
    session.scalar = AsyncMock(return_value=object())  # không phải ExternalQueryRecord
    assert (
        await repo.get_latest_usable_record(workspace_id=uuid.uuid4(), system_code="cic", lookup_key="x")
    ) is None
    session.scalar = AsyncMock(return_value=None)
    assert (
        await repo.get_latest_usable_record(
            workspace_id=uuid.uuid4(), system_code="T24", lookup_key="x", full_snapshot_only=True
        )
    ) is None


# ------------------------------------------------------------------------- CIC


@pytest.mark.asyncio
async def test_cic_cache_hit_does_not_call_gateway_nor_write():
    svc, ws, gw, added, _ = _make_service()
    cached = _record(ws.workspace_id, "CIC", TAX, {"tax_code": TAX, "credit_score": 700})
    svc.records.get_latest_usable_record = AsyncMock(return_value=cached)

    out = await svc.query_cic_direct(workspace_id=ws.workspace_id, user_id=uuid.uuid4())

    assert out.is_cached is True
    assert out.record_id == cached.record_id
    assert out.report["credit_score"] == 700
    assert out.identity_mismatch_warning is False
    gw.cic.get_credit_report.assert_not_awaited()
    assert added == []


@pytest.mark.asyncio
async def test_cic_force_refresh_calls_gateway_once_and_inserts_record():
    svc, ws, gw, added, _ = _make_service()
    svc.records.get_latest_usable_record = AsyncMock(
        return_value=_record(ws.workspace_id, "CIC", TAX, {"tax_code": TAX})
    )
    uid = uuid.uuid4()

    out = await svc.query_cic_direct(workspace_id=ws.workspace_id, user_id=uid, force_refresh=True)

    assert out.is_cached is False
    gw.cic.get_credit_report.assert_awaited_once()
    assert len(added) == 1 and added[0].user_id == uid and added[0].run_id is None
    assert out.record_id == added[0].record_id


@pytest.mark.asyncio
async def test_cic_cache_miss_falls_back_to_live_and_mismatch_is_recomputed_on_cache():
    svc, ws, gw, added, _ = _make_service()
    svc.records.get_latest_usable_record = AsyncMock(return_value=None)
    out = await svc.query_cic_direct(workspace_id=ws.workspace_id, user_id=uuid.uuid4())
    assert out.is_cached is False and len(added) == 1
    gw.cic.get_credit_report.assert_awaited_once()

    # Cache bản ghi của MST khác -> cờ lệch định danh vẫn bật
    other = _record(ws.workspace_id, "CIC", "0309876543", {"tax_code": "0309876543"})
    svc.records.get_latest_usable_record = AsyncMock(return_value=other)
    out2 = await svc.query_cic_direct(
        workspace_id=ws.workspace_id, user_id=uuid.uuid4(), requested_tax_code="0309876543"
    )
    assert out2.is_cached is True and out2.identity_mismatch_warning is True


@pytest.mark.asyncio
async def test_cic_not_found_snapshot_is_cached_with_empty_report():
    svc, ws, gw, _, _ = _make_service()
    svc.records.get_latest_usable_record = AsyncMock(
        return_value=_record(ws.workspace_id, "CIC", TAX, {"found": False, "tax_code": TAX}, "NOT_FOUND")
    )
    out = await svc.query_cic_direct(workspace_id=ws.workspace_id, user_id=uuid.uuid4())
    assert out.is_cached is True and out.response_status == "NOT_FOUND" and out.report is None
    gw.cic.get_credit_report.assert_not_awaited()


# ------------------------------------------------------------------------- T24


@pytest.mark.asyncio
async def test_t24_cache_hit_filters_dates_in_memory_without_gateway():
    svc, ws, gw, added, _ = _make_service()
    snap = _record(
        ws.workspace_id,
        "T24",
        CIF,
        {"cif_code": CIF, "summary": {}, "accounts": _t24_accounts()},
    )
    svc.records.get_latest_usable_record = AsyncMock(return_value=snap)

    out = await svc.query_t24_direct(
        workspace_id=ws.workspace_id,
        user_id=uuid.uuid4(),
        start_date=date(2026, 8, 1),
        end_date=date(2026, 8, 31),
    )

    assert out.is_cached is True and out.record_id == snap.record_id
    assert out.start_date == date(2026, 8, 1) and out.end_date == date(2026, 8, 31)
    assert out.summary["transaction_count"] == 2
    assert Decimal(out.summary["total_credit_transactions"]) == Decimal("200")
    assert Decimal(out.summary["total_debit_transactions"]) == Decimal("50")
    gw.t24.get_accounts.assert_not_awaited()
    assert added == []
    # Chỉ tìm full snapshot trước
    assert svc.records.get_latest_usable_record.await_args_list[0].kwargs["full_snapshot_only"] is True


@pytest.mark.asyncio
async def test_t24_live_always_fetches_and_stores_full_snapshot_but_returns_filtered():
    svc, ws, gw, added, _ = _make_service()
    svc.records.get_latest_usable_record = AsyncMock(return_value=None)

    out = await svc.query_t24_direct(
        workspace_id=ws.workspace_id,
        user_id=uuid.uuid4(),
        start_date=date(2026, 8, 1),
        end_date=date(2026, 8, 31),
    )

    gw.t24.get_accounts.assert_awaited_once_with(CIF, start=None, end=None)
    assert len(added) == 1
    rec = added[0]
    assert rec.start_date is None and rec.end_date is None
    assert rec.response_result["summary"]["transaction_count"] == 4  # full
    assert len(rec.response_result["accounts"][0]["transactions"]) == 4
    assert out.is_cached is False
    assert out.summary["transaction_count"] == 2  # đã lọc
    assert out.start_date == date(2026, 8, 1)


@pytest.mark.asyncio
async def test_t24_force_refresh_bypasses_cache():
    svc, ws, gw, added, _ = _make_service()
    svc.records.get_latest_usable_record = AsyncMock(
        return_value=_record(ws.workspace_id, "T24", CIF, {"accounts": []})
    )
    out = await svc.query_t24_direct(workspace_id=ws.workspace_id, user_id=uuid.uuid4(), force_refresh=True)
    assert out.is_cached is False and len(added) == 1
    gw.t24.get_accounts.assert_awaited_once()


@pytest.mark.asyncio
async def test_t24_failed_live_records_failed_row_and_raises():
    gw = AsyncMock()
    gw.t24.get_accounts = AsyncMock(side_effect=ExternalSourceError("T24", "boom"))
    svc, ws, _, added, _ = _make_service(gateway=gw)
    svc.records.get_latest_usable_record = AsyncMock(return_value=None)
    with pytest.raises(ExternalSourceError):
        await svc.query_t24_direct(workspace_id=ws.workspace_id, user_id=uuid.uuid4())
    assert len(added) == 1 and added[0].response_status == "FAILED"


# ---------------------------------------------------------------- GET /latest


@pytest.mark.asyncio
async def test_get_latest_snapshots_reads_db_only_and_controller_wraps_it():
    svc, ws, gw, added, session = _make_service()
    cic_rec = _record(ws.workspace_id, "CIC", TAX, {"tax_code": TAX, "credit_score": 700})
    t24_rec = _record(ws.workspace_id, "T24", CIF, {"accounts": _t24_accounts()})

    async def _latest(**kw):
        return cic_rec if kw["system_code"] == "CIC" else t24_rec

    svc.records.get_latest_usable_record = AsyncMock(side_effect=_latest)
    out = await svc.get_latest_workspace_snapshots(ws.workspace_id)
    assert out.cic is not None and out.cic.is_cached and out.cic.record_id == cic_rec.record_id
    assert out.t24 is not None and out.t24.summary["transaction_count"] == 4
    gw.cic.get_credit_report.assert_not_awaited()
    gw.t24.get_accounts.assert_not_awaited()
    assert added == []

    # Controller: chưa có snapshot nào -> {cic: None, t24: None} (session.scalar trả object không phải record)
    result = await get_latest_external_queries(ws=ws, session=session)
    assert result.workspace_id == ws.workspace_id
    assert result.cic is None and result.t24 is None


@pytest.mark.asyncio
async def test_get_latest_skips_t24_when_no_cif():
    svc, ws, _, _, _ = _make_service(cif=None)
    svc.records.get_latest_usable_record = AsyncMock(
        return_value=_record(ws.workspace_id, "CIC", TAX, {"tax_code": TAX})
    )
    out = await svc.get_latest_workspace_snapshots(ws.workspace_id)
    assert out.cic is not None and out.t24 is None


# -------------------------------------------------------------------- prefetch


@pytest.mark.asyncio
async def test_prefetch_fetches_when_empty_and_skips_when_cached():
    svc, ws, gw, added, _ = _make_service()
    actor = uuid.uuid4()
    svc.records.get_latest_usable_record = AsyncMock(return_value=None)
    res = await svc.prefetch_workspace_external_sources(workspace_id=ws.workspace_id, actor_user_id=actor)
    assert res == {"CIC": "FETCHED", "T24": "FETCHED"}
    assert len(added) == 2 and all(r.user_id == actor and r.run_id is None for r in added)

    gw.cic.get_credit_report.reset_mock()
    gw.t24.get_accounts.reset_mock()
    svc.records.get_latest_usable_record = AsyncMock(
        return_value=_record(ws.workspace_id, "CIC", TAX, {"accounts": []})
    )
    res2 = await svc.prefetch_workspace_external_sources(workspace_id=ws.workspace_id, actor_user_id=actor)
    assert res2 == {"CIC": "SKIPPED_CACHED", "T24": "SKIPPED_CACHED"}
    gw.cic.get_credit_report.assert_not_awaited()
    gw.t24.get_accounts.assert_not_awaited()


@pytest.mark.asyncio
async def test_prefetch_is_best_effort_and_skips_without_cif():
    gw = AsyncMock()
    gw.cic.get_credit_report = AsyncMock(side_effect=ExternalSourceError("CIC", "down"))
    svc, ws, _, _, _ = _make_service(cif=None, gateway=gw)
    svc.records.get_latest_usable_record = AsyncMock(return_value=None)
    res = await svc.prefetch_workspace_external_sources(workspace_id=ws.workspace_id, actor_user_id=uuid.uuid4())
    assert res == {"CIC": "FAILED", "T24": "SKIPPED_NO_CIF"}


# ----------------------------------------------------------------- cho Agent


@pytest.mark.asyncio
async def test_agent_cic_hit_reuses_record_id_and_miss_records_with_run_id():
    svc, ws, gw, added, _ = _make_service()
    cached = _record(ws.workspace_id, "CIC", TAX, {"tax_code": TAX, "credit_score": 700})
    svc.records.get_latest_usable_record = AsyncMock(return_value=cached)
    hit = await svc.get_or_fetch_cic_for_agent(
        workspace_id=ws.workspace_id, lookup_tax_code=TAX, run_id=uuid.uuid4()
    )
    assert hit.is_cached and hit.record_id == cached.record_id and hit.payload["credit_score"] == 700
    gw.cic.get_credit_report.assert_not_awaited()
    assert added == []

    svc.records.get_latest_usable_record = AsyncMock(return_value=None)
    run_id = uuid.uuid4()
    miss = await svc.get_or_fetch_cic_for_agent(workspace_id=ws.workspace_id, lookup_tax_code=TAX, run_id=run_id)
    assert not miss.is_cached
    gw.cic.get_credit_report.assert_awaited_once()
    assert len(added) == 1 and added[0].run_id == run_id and added[0].user_id is None


@pytest.mark.asyncio
async def test_agent_t24_hit_filters_and_miss_stores_full_snapshot_with_run_id():
    svc, ws, gw, added, _ = _make_service()
    snap = _record(ws.workspace_id, "T24", CIF, {"accounts": _t24_accounts()})
    svc.records.get_latest_usable_record = AsyncMock(return_value=snap)
    hit = await svc.get_or_fetch_t24_for_agent(
        workspace_id=ws.workspace_id,
        lookup_cif=CIF,
        run_id=uuid.uuid4(),
        start_date=date(2026, 9, 1),
        end_date=date(2026, 9, 30),
    )
    assert hit.is_cached and hit.record_id == snap.record_id
    assert hit.summary["transaction_count"] == 1
    gw.t24.get_accounts.assert_not_awaited()

    svc.records.get_latest_usable_record = AsyncMock(return_value=None)
    run_id = uuid.uuid4()
    miss = await svc.get_or_fetch_t24_for_agent(workspace_id=ws.workspace_id, lookup_cif=CIF, run_id=run_id)
    gw.t24.get_accounts.assert_awaited_once_with(CIF, start=None, end=None)
    assert not miss.is_cached and miss.summary["transaction_count"] == 4
    assert len(added) == 1 and added[0].run_id == run_id and added[0].start_date is None


@pytest.mark.asyncio
async def test_agent_without_run_id_does_not_persist_on_miss():
    svc, ws, _, added, _ = _make_service()
    svc.records.get_latest_usable_record = AsyncMock(return_value=None)
    res = await svc.get_or_fetch_cic_for_agent(workspace_id=ws.workspace_id, lookup_tax_code=TAX, run_id=None)
    assert res.record_id is not None and added == []


# ======================================================================================
# Phase 2 — Worker `sync_dms`: pre-fetch CIC/T24, idempotent, non-blocking, actor fallback
# ======================================================================================

from app.core.enums import UserRole  # noqa: E402
from app.modules.identity.models import User  # noqa: E402
from app.workers.schemas import SyncDmsPayload  # noqa: E402
from app.workers.tasks import sync_dms as sync_dms_module  # noqa: E402


class _Nested:
    """Giả `session.begin_nested()` (savepoint) — async context manager."""

    def __init__(self) -> None:
        self.entered = 0

    async def __aenter__(self):
        self.entered += 1
        return self

    async def __aexit__(self, *exc):
        return False


class _Scalars:
    def all(self):
        return []


class _SessionScope:
    def __init__(self, session):
        self._session = session

    def __call__(self):
        return self

    async def __aenter__(self):
        return self._session

    async def __aexit__(self, *exc):
        return False


def _worker_env(monkeypatch, *, cif: str | None = CIF, gateway=None):
    """Chạy `sync_dms` thật với session giả; repository cache có trạng thái (đọc danh sách `added`)."""
    _svc, ws, gw, added, session = _make_service(cif=cif, gateway=gateway)
    ws.status = WorkspaceStatus.CREATED
    admin_id = uuid.uuid4()
    session.get = AsyncMock(
        side_effect=lambda model, pk: ws
        if model is Workspace
        else User(user_id=pk, username="a", role=UserRole.ADMIN)
    )
    session.scalars = AsyncMock(return_value=_Scalars())
    nested = _Nested()
    session.begin_nested = lambda: nested

    async def _latest(self, *, workspace_id, system_code, lookup_key, full_snapshot_only=False, exact_range=None):
        for r in reversed(added):
            if r.lookup_key == lookup_key and r.response_status in ("SUCCESS", "NOT_FOUND"):
                return r
        return None

    monkeypatch.setattr(ExternalQueryRecordRepository, "get_latest_usable_record", _latest)

    gw.dms.list_documents = AsyncMock(return_value=[])
    events: list[dict] = []

    async def _publish(ev):
        events.append(ev)

    monkeypatch.setattr(sync_dms_module, "session_scope", _SessionScope(session))
    monkeypatch.setattr(sync_dms_module, "get_external_gateway", lambda: gw)
    monkeypatch.setattr(sync_dms_module, "set_workspace_sync_state", AsyncMock())
    monkeypatch.setattr(sync_dms_module, "publish_workspace_event", _publish)
    monkeypatch.setattr(sync_dms_module, "workspace_documents_processed", AsyncMock(return_value=True))
    return ws, gw, added, session, events, admin_id, nested


def _payload(ws, admin_id, **kw) -> dict:
    return SyncDmsPayload(
        workspace_id=ws.workspace_id,
        application_id=ws.credit_application_id,
        triggered_by=admin_id,
        **kw,
    ).to_transport_dict()


async def test_worker_prefetch_first_run_saves_cic_and_t24_with_triggered_by(monkeypatch):
    ws, gw, added, _, events, admin_id, nested = _worker_env(monkeypatch)
    await sync_dms_module.sync_dms({}, _payload(ws, admin_id))
    gw.cic.get_credit_report.assert_awaited_once()
    gw.t24.get_accounts.assert_awaited_once()
    assert len(added) == 2
    assert all(r.user_id == admin_id and r.run_id is None for r in added)
    assert {r.lookup_key for r in added} == {TAX, CIF}
    assert nested.entered == 1  # chạy trong savepoint
    assert any("CIC & Core Banking T24" in e.get("step", "") for e in events)
    assert ws.status == WorkspaceStatus.READY


async def test_worker_force_retry_does_not_call_gateway_again(monkeypatch):
    ws, gw, added, _, _, admin_id, _ = _worker_env(monkeypatch)
    await sync_dms_module.sync_dms({}, _payload(ws, admin_id))
    assert len(added) == 2

    gw.cic.get_credit_report.reset_mock()
    gw.t24.get_accounts.reset_mock()
    await sync_dms_module.sync_dms({}, _payload(ws, admin_id, force=True))
    gw.cic.get_credit_report.assert_not_awaited()
    gw.t24.get_accounts.assert_not_awaited()
    assert len(added) == 2


async def test_worker_without_cif_still_syncs_and_marks_ready(monkeypatch):
    ws, gw, added, _, _, admin_id, _ = _worker_env(monkeypatch, cif=None)
    await sync_dms_module.sync_dms({}, _payload(ws, admin_id))
    gw.cic.get_credit_report.assert_awaited_once()
    gw.t24.get_accounts.assert_not_awaited()
    assert [r.lookup_key for r in added] == [TAX]
    assert ws.status == WorkspaceStatus.READY


async def test_worker_gateway_error_does_not_break_sync_or_ready(monkeypatch):
    gw = AsyncMock()
    gw.cic.get_credit_report = AsyncMock(side_effect=ExternalSourceError("CIC", "down"))
    gw.t24.get_accounts = AsyncMock(side_effect=ExternalSourceError("T24", "down"))
    ws, _, _, _, events, admin_id, _ = _worker_env(monkeypatch, gateway=gw)
    await sync_dms_module.sync_dms({}, _payload(ws, admin_id))
    assert ws.status == WorkspaceStatus.READY
    assert not any(e.get("type") == "workspace_failed" for e in events)
    assert any(e.get("type") == "workspace_ready" for e in events)


async def test_worker_unexpected_prefetch_exception_is_swallowed(monkeypatch):
    ws, _, added, _, events, admin_id, _ = _worker_env(monkeypatch)
    monkeypatch.setattr(
        ExternalQueryService,
        "prefetch_workspace_external_sources",
        AsyncMock(side_effect=RuntimeError("boom")),
    )
    await sync_dms_module.sync_dms({}, _payload(ws, admin_id))
    assert added == []
    assert ws.status == WorkspaceStatus.READY
    assert not any(e.get("type") == "workspace_failed" for e in events)


async def test_worker_skips_prefetch_for_closed_workspace(monkeypatch):
    ws, gw, added, _, _, admin_id, _ = _worker_env(monkeypatch)
    ws.status = WorkspaceStatus.CLOSED
    await sync_dms_module.sync_dms({}, _payload(ws, admin_id))
    gw.cic.get_credit_report.assert_not_awaited()
    assert added == []


async def test_worker_skips_prefetch_when_no_actor_resolvable(monkeypatch):
    ws, gw, added, session, _, _, _ = _worker_env(monkeypatch)
    session.scalar = AsyncMock(return_value=None)  # không có assignment / admin
    await sync_dms_module.sync_dms({}, _payload(ws, None))
    gw.cic.get_credit_report.assert_not_awaited()
    assert added == []
    assert ws.status == WorkspaceStatus.READY


# ---- _resolve_prefetch_actor_id


async def test_resolve_actor_prefers_existing_triggered_by():
    ws = Workspace(workspace_id=uuid.uuid4())
    uid = uuid.uuid4()
    session = AsyncMock()
    session.get = AsyncMock(return_value=User(user_id=uid))
    assert await sync_dms_module._resolve_prefetch_actor_id(session, ws, uid) == uid
    session.scalar.assert_not_awaited()


async def test_resolve_actor_falls_back_to_assignment_admin_then_active_admin():
    ws = Workspace(workspace_id=uuid.uuid4())
    assign_admin, any_admin = uuid.uuid4(), uuid.uuid4()
    session = AsyncMock()
    session.get = AsyncMock(return_value=None)  # triggered_by không còn tồn tại
    session.scalar = AsyncMock(side_effect=[assign_admin])
    assert await sync_dms_module._resolve_prefetch_actor_id(session, ws, uuid.uuid4()) == assign_admin

    session.get.reset_mock()
    session.scalar = AsyncMock(side_effect=[None, any_admin])
    assert await sync_dms_module._resolve_prefetch_actor_id(session, ws, None) == any_admin
    session.get.assert_not_awaited()  # triggered_by=None không tra bảng users

    session.scalar = AsyncMock(side_effect=[None, None])
    assert await sync_dms_module._resolve_prefetch_actor_id(session, ws, None) is None


# ======================================================================================
# Phase 3 — Tool `query_cic` / `query_t24` Cache-First qua ExternalQueryService
# ======================================================================================

from contextlib import asynccontextmanager  # noqa: E402

from app.modules.external_query.repositories import external_query_repository as _repo_mod  # noqa: E402
from app.modules.investigation.tools.query_cic import QueryCicTool  # noqa: E402
from app.modules.investigation.tools.query_t24 import QueryT24Tool  # noqa: E402


def _tool_env(monkeypatch, *, cached, gateway=None):
    """Service thật (session giả) + tool dùng chung session; `cached` = snapshot trả về từ repository."""
    _, ws, gw, added, session = _make_service(gateway=gateway)
    company = session.execute.return_value._row[2]
    system = session.scalar.return_value

    async def _scalar(stmt, *a, **k):
        entity = stmt.column_descriptions[0]["entity"]
        return system if entity is ExternalSourceSystem else company

    session.scalar = AsyncMock(side_effect=_scalar)
    monkeypatch.setattr(
        _repo_mod.ExternalQueryRecordRepository, "get_latest_usable_record", AsyncMock(return_value=cached)
    )

    @asynccontextmanager
    async def factory():
        yield session

    return ws, gw, added, factory


@pytest.mark.asyncio
async def test_tool_cic_cache_hit_returns_cached_record_without_gateway(monkeypatch):
    ws_id = uuid.uuid4()
    cached = _record(ws_id, "CIC", TAX, {"tax_code": TAX, "credit_score": 700})
    ws, gw, added, factory = _tool_env(monkeypatch, cached=cached)
    tool = QueryCicTool(ws.workspace_id, run_id=uuid.uuid4(), gateway=gw, session_factory=factory)
    res = await tool.run()
    res2 = await tool.run()
    assert not res.is_error
    assert res.content["is_cached"] is True
    assert res.content["queried_at"] == NOW.isoformat()
    assert res.content["record_id"] == str(cached.record_id)
    assert res.sources[0]["external_query_record_id"] == str(cached.record_id)
    assert res.sources[0]["record_id"] == str(cached.record_id)
    assert res2.content["record_id"] == str(cached.record_id)
    gw.cic.get_credit_report.assert_not_awaited()
    assert added == []  # gọi lặp không sinh bản ghi mới


@pytest.mark.asyncio
async def test_tool_cic_cache_miss_one_gateway_call_records_run_id_and_guardrail(monkeypatch):
    ws, gw, added, factory = _tool_env(monkeypatch, cached=None)
    run_id = uuid.uuid4()
    tool = QueryCicTool(ws.workspace_id, run_id=run_id, gateway=gw, session_factory=factory)
    res = await tool.run()
    blocked = await tool.run(tax_code="0309876543")
    assert not res.is_error and res.content["is_cached"] is False
    gw.cic.get_credit_report.assert_awaited_once()
    assert len(added) == 1 and added[0].run_id == run_id and added[0].user_id is None
    assert res.content["record_id"] == str(added[0].record_id)
    assert blocked.is_error and "không khớp với doanh nghiệp" in blocked.content["error"]
    assert len(added) == 1


@pytest.mark.asyncio
async def test_tool_cic_gateway_error_returns_tool_error(monkeypatch):
    gw = AsyncMock()
    gw.cic.get_credit_report = AsyncMock(side_effect=ExternalSourceError("CIC down"))
    ws, gw, _, factory = _tool_env(monkeypatch, cached=None, gateway=gw)
    res = await QueryCicTool(ws.workspace_id, run_id=uuid.uuid4(), gateway=gw, session_factory=factory).run()
    assert res.is_error and res.content["system_code"] == "CIC"


@pytest.mark.asyncio
async def test_tool_t24_cache_hit_filters_dates_in_memory_without_gateway(monkeypatch):
    snap = _record(uuid.uuid4(), "T24", CIF, {"accounts": _t24_accounts()})
    ws, gw, added, factory = _tool_env(monkeypatch, cached=snap)
    tool = QueryT24Tool(ws.workspace_id, run_id=uuid.uuid4(), gateway=gw, session_factory=factory)
    res = await tool.run(start_date="2026-08-01", end_date="2026-08-31")
    res_tax = await tool.run(cif_code=TAX)  # tax_code của chính công ty -> tự chuyển sang CIF
    blocked = await tool.run(cif_code="CIF000002")
    res_full = await tool.run()
    assert not res.is_error and res.content["is_cached"] is True
    assert res.content["record_id"] == str(snap.record_id)
    assert res.sources[0]["external_query_record_id"] == str(snap.record_id)
    assert res.content["summary"]["transaction_count"] == 2
    assert res.content["start_date"] == "2026-08-01"
    assert res_tax.content["cif_code"] == CIF
    assert res_full.content["summary"]["transaction_count"] == 4
    assert blocked.is_error and "không khớp với doanh nghiệp" in blocked.content["error"]
    gw.t24.get_accounts.assert_not_awaited()
    assert added == []


@pytest.mark.asyncio
async def test_tool_t24_cache_miss_one_gateway_call_records_full_snapshot_with_run_id(monkeypatch):
    ws, gw, added, factory = _tool_env(monkeypatch, cached=None)
    run_id = uuid.uuid4()
    res = await QueryT24Tool(ws.workspace_id, run_id=run_id, gateway=gw, session_factory=factory).run(
        start_date="2026-09-01", end_date="2026-09-30"
    )
    gw.t24.get_accounts.assert_awaited_once_with(CIF, start=None, end=None)
    assert res.content["is_cached"] is False and res.content["summary"]["transaction_count"] == 1
    assert len(added) == 1 and added[0].run_id == run_id and added[0].start_date is None
    assert res.content["record_id"] == str(added[0].record_id)


@pytest.mark.asyncio
async def test_tool_without_run_id_cache_miss_calls_gateway_but_does_not_persist(monkeypatch):
    ws, gw, added, factory = _tool_env(monkeypatch, cached=None)
    res = await QueryCicTool(ws.workspace_id, run_id=None, gateway=gw, session_factory=factory).run()
    assert not res.is_error and res.sources[0]["record_id"]
    gw.cic.get_credit_report.assert_awaited_once()
    assert added == []


# ======================================================================================
# Phase 5 — Bổ sung: FAILED/TIMEOUT không là cache, SQL lọc trạng thái, UC-05a cho T24
# ======================================================================================


def _stateful_repo(monkeypatch, added):
    async def _latest(self, *, workspace_id, system_code, lookup_key, full_snapshot_only=False, exact_range=None):
        for r in reversed(added):
            if r.lookup_key == lookup_key and r.response_status in ("SUCCESS", "NOT_FOUND"):
                return r
        return None

    monkeypatch.setattr(ExternalQueryRecordRepository, "get_latest_usable_record", _latest)


@pytest.mark.asyncio
async def test_repository_query_only_selects_success_and_not_found_statuses():
    session = AsyncMock()
    session.scalar = AsyncMock(return_value=None)
    await ExternalQueryRecordRepository(session).get_latest_usable_record(
        workspace_id=uuid.uuid4(), system_code="t24", lookup_key=CIF, full_snapshot_only=True
    )
    sql = str(session.scalar.await_args.args[0].compile(compile_kwargs={"literal_binds": True}))
    assert "'SUCCESS'" in sql and "'NOT_FOUND'" in sql
    assert "'FAILED'" not in sql and "'TIMEOUT'" not in sql
    assert "start_date IS NULL" in sql and "end_date IS NULL" in sql
    assert "'T24'" in sql  # system_code được upper()
    assert "queried_at DESC" in sql and "LIMIT 1" in sql.upper()


@pytest.mark.asyncio
async def test_failed_then_timeout_records_are_not_cache_and_gateway_is_called_again(monkeypatch):
    svc, ws, gw, added, _ = _make_service()
    _stateful_repo(monkeypatch, added)
    uid = uuid.uuid4()

    # Lần 1: gateway lỗi -> ghi bản ghi FAILED, ném lỗi
    gw.cic.get_credit_report = AsyncMock(side_effect=ExternalSourceError("CIC", "down"))
    with pytest.raises(ExternalSourceError):
        await svc.query_cic_direct(workspace_id=ws.workspace_id, user_id=uid)
    assert [r.response_status for r in added] == ["FAILED"]

    # Thêm bản ghi TIMEOUT: vẫn không được dùng làm cache
    added.append(_record(ws.workspace_id, "CIC", TAX, {"error": "t/o"}, "TIMEOUT"))

    # Lần 2 (force_refresh=False): không có cache khả dụng -> phải gọi lại Gateway
    gw.cic.get_credit_report = AsyncMock(return_value={"tax_code": TAX, "credit_score": 650})
    out = await svc.query_cic_direct(workspace_id=ws.workspace_id, user_id=uid)
    assert out.is_cached is False
    gw.cic.get_credit_report.assert_awaited_once()

    # Lần 3: đã có SUCCESS -> cache hit, không gọi thêm
    out3 = await svc.query_cic_direct(workspace_id=ws.workspace_id, user_id=uid)
    assert out3.is_cached is True and out3.record_id == out.record_id
    gw.cic.get_credit_report.assert_awaited_once()


@pytest.mark.asyncio
async def test_t24_failed_record_is_not_cache_for_agent_and_prefetch(monkeypatch):
    svc, ws, gw, added, _ = _make_service()
    _stateful_repo(monkeypatch, added)
    added.append(_record(ws.workspace_id, "T24", CIF, {"error": "x"}, "FAILED"))
    added.append(_record(ws.workspace_id, "CIC", TAX, {"error": "x"}, "TIMEOUT"))

    res = await svc.prefetch_workspace_external_sources(workspace_id=ws.workspace_id, actor_user_id=uuid.uuid4())
    assert res == {"CIC": "FETCHED", "T24": "FETCHED"}
    gw.cic.get_credit_report.assert_awaited_once()
    gw.t24.get_accounts.assert_awaited_once()


@pytest.mark.asyncio
async def test_t24_identity_mismatch_warning_uc05a_on_cache_and_live():
    other_cif = "CIF999999"
    svc, ws, gw, added, _ = _make_service()

    # Live: tra CIF khác hồ sơ vay -> bật cảnh báo
    svc.records.get_latest_usable_record = AsyncMock(return_value=None)
    live = await svc.query_t24_direct(workspace_id=ws.workspace_id, user_id=uuid.uuid4(), requested_cif=other_cif)
    assert live.identity_mismatch_warning is True and live.warning_message
    gw.t24.get_accounts.assert_awaited_once_with(other_cif, start=None, end=None)

    # Cache hit của CIF khác -> cờ được tính lại, vẫn bật
    svc.records.get_latest_usable_record = AsyncMock(
        return_value=_record(ws.workspace_id, "T24", other_cif, {"accounts": _t24_accounts()})
    )
    cached = await svc.query_t24_direct(workspace_id=ws.workspace_id, user_id=uuid.uuid4(), requested_cif=other_cif)
    assert cached.is_cached is True and cached.identity_mismatch_warning is True

    # CIF của chính hồ sơ -> không cảnh báo
    svc.records.get_latest_usable_record = AsyncMock(
        return_value=_record(ws.workspace_id, "T24", CIF, {"accounts": _t24_accounts()})
    )
    ok = await svc.query_t24_direct(workspace_id=ws.workspace_id, user_id=uuid.uuid4())
    assert ok.identity_mismatch_warning is False


@pytest.mark.asyncio
async def test_t24_invalid_date_range_rejected_before_any_io():
    from app.core.exceptions import BadRequestError

    svc, ws, gw, added, _ = _make_service()
    with pytest.raises(BadRequestError):
        await svc.query_t24_direct(
            workspace_id=ws.workspace_id,
            user_id=uuid.uuid4(),
            start_date=date(2026, 9, 1),
            end_date=date(2026, 8, 1),
        )
    gw.t24.get_accounts.assert_not_awaited()
    assert added == []
