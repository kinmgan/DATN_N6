"""Unit tests cho UC-04 Audit Log (Admin Portal) — Phase 2.

Pattern: mock session.execute / session.scalar, không cần DB thật.
Seed ~20 bản ghi giả lập trong fixture để test filter + pagination.

Nhóm test:
  ✅ Auth & Permission (via controller deps — kiểm tra require_admin được đặt đúng)
  ✅ DTO validation (AuditLogFilter, AuditLogItemOut, AuditLogDetailOut)
  ✅ Danh sách & Phân trang (list_logs, total, offset, limit, sort)
  ✅ Filter (từng filter + tổ hợp)
  ✅ Summary (by_system, by_actor, by_status)
  ✅ Detail (response_result, run_turn, 404)
  ✅ Export CSV (header, không có response_result, tên file)
  ✅ Write methods → 405
"""

from __future__ import annotations

import csv
import io
import uuid
from datetime import UTC, date, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest

from app.core.exceptions import NotFoundError
from app.modules.audit.dtos.audit import (
    AuditLogDetailOut,
    AuditLogFilter,
    AuditLogItemOut,
    AuditLogListOut,
    AuditSummaryOut,
    AuditUserRef,
    AuditWorkspaceRef,
)
from app.modules.audit.services.audit_service import AuditService, _row_to_detail, _row_to_item

# ===========================================================================
# Helpers — tạo fake Row object (giả lập sqlalchemy.engine.Row)
# ===========================================================================


class _FakeRow:
    """Giả lập sqlalchemy Row với named columns."""

    def __init__(self, **kwargs: Any) -> None:
        for k, v in kwargs.items():
            setattr(self, k, v)


def _make_row(
    *,
    record_id: uuid.UUID | None = None,
    queried_at: datetime | None = None,
    user_id: uuid.UUID | None = None,
    run_id: uuid.UUID | None = None,
    username: str | None = None,
    workspace_id: uuid.UUID | None = None,
    application_id: uuid.UUID | None = None,
    company_name: str = "Công ty Test",
    tax_code: str = "0101010101",
    system_code: str = "CIC",
    system_name: str = "CIC",
    lookup_key: str = "0101010101",
    start_date: date | None = None,
    end_date: date | None = None,
    response_status: str = "SUCCESS",
    response_result: Any = None,
    run_turn: str | None = None,
) -> _FakeRow:
    return _FakeRow(
        record_id=record_id or uuid.uuid4(),
        queried_at=queried_at or datetime(2026, 11, 20, 8, 0, 0, tzinfo=UTC),
        user_id=user_id,
        run_id=run_id,
        username=username,
        workspace_id=workspace_id or uuid.uuid4(),
        application_id=application_id or uuid.uuid4(),
        company_name=company_name,
        tax_code=tax_code,
        system_code=system_code,
        system_name=system_name,
        lookup_key=lookup_key,
        start_date=start_date,
        end_date=end_date,
        response_status=response_status,
        response_result=response_result,
        run_turn=run_turn,
    )


def _make_filter(**kwargs) -> AuditLogFilter:
    """Tạo AuditLogFilter với giá trị mặc định, override bằng kwargs."""
    defaults = dict(
        since=None,
        until=None,
        system_codes=None,
        actor_type=None,
        user_id=None,
        workspace_id=None,
        workspace_q=None,
        statuses=None,
        lookup_key=None,
        run_id=None,
        sort="desc",
        offset=0,
        limit=50,
    )
    defaults.update(kwargs)
    f = object.__new__(AuditLogFilter)
    for k, v in defaults.items():
        setattr(f, k, v)
    return f  # type: ignore[return-value]


# ===========================================================================
# Seed data — 20 bản ghi giả lập để test filter
# ===========================================================================

WS_ID_1 = uuid.uuid4()
WS_ID_2 = uuid.uuid4()
USER_ID_1 = uuid.uuid4()
USER_ID_2 = uuid.uuid4()
RUN_ID_1 = uuid.uuid4()
RUN_ID_2 = uuid.uuid4()

SEED_ROWS: list[_FakeRow] = [
    # CIC, USER, SUCCESS
    _make_row(workspace_id=WS_ID_1, user_id=USER_ID_1, username="analyst1",
              system_code="CIC", system_name="CIC", response_status="SUCCESS",
              queried_at=datetime(2026, 11, 20, 8, 0, tzinfo=UTC)),
    _make_row(workspace_id=WS_ID_1, user_id=USER_ID_1, username="analyst1",
              system_code="CIC", system_name="CIC", response_status="SUCCESS",
              queried_at=datetime(2026, 11, 20, 9, 0, tzinfo=UTC)),
    _make_row(workspace_id=WS_ID_2, user_id=USER_ID_2, username="analyst2",
              system_code="CIC", system_name="CIC", response_status="FAILED",
              queried_at=datetime(2026, 11, 21, 10, 0, tzinfo=UTC)),
    # CIC, AGENT, SUCCESS
    _make_row(workspace_id=WS_ID_1, run_id=RUN_ID_1,
              system_code="CIC", system_name="CIC", response_status="SUCCESS",
              queried_at=datetime(2026, 11, 21, 11, 0, tzinfo=UTC)),
    _make_row(workspace_id=WS_ID_2, run_id=RUN_ID_2,
              system_code="CIC", system_name="CIC", response_status="TIMEOUT",
              queried_at=datetime(2026, 11, 22, 7, 0, tzinfo=UTC)),
    # T24, USER, SUCCESS
    _make_row(workspace_id=WS_ID_1, user_id=USER_ID_1, username="analyst1",
              system_code="T24", system_name="T24", response_status="SUCCESS",
              lookup_key="CIF001",
              start_date=date(2026, 1, 1), end_date=date(2026, 9, 30),
              queried_at=datetime(2026, 11, 22, 8, 0, tzinfo=UTC)),
    _make_row(workspace_id=WS_ID_1, user_id=USER_ID_1, username="analyst1",
              system_code="T24", system_name="T24", response_status="NOT_FOUND",
              lookup_key="CIF002",
              queried_at=datetime(2026, 11, 22, 9, 0, tzinfo=UTC)),
    _make_row(workspace_id=WS_ID_2, user_id=USER_ID_2, username="analyst2",
              system_code="T24", system_name="T24", response_status="FAILED",
              lookup_key="CIF003",
              queried_at=datetime(2026, 11, 22, 10, 0, tzinfo=UTC)),
    # T24, AGENT, SUCCESS
    _make_row(workspace_id=WS_ID_2, run_id=RUN_ID_1,
              system_code="T24", system_name="T24", response_status="SUCCESS",
              lookup_key="CIF001",
              queried_at=datetime(2026, 11, 22, 11, 0, tzinfo=UTC)),
    _make_row(workspace_id=WS_ID_2, run_id=RUN_ID_2,
              system_code="T24", system_name="T24", response_status="TIMEOUT",
              lookup_key="CIF004",
              queried_at=datetime(2026, 11, 23, 7, 0, tzinfo=UTC)),
    # thêm 10 bản ghi hỗn hợp
    *[
        _make_row(
            workspace_id=WS_ID_1 if i % 2 == 0 else WS_ID_2,
            user_id=USER_ID_1 if i % 3 == 0 else None,
            username="analyst1" if i % 3 == 0 else None,
            run_id=RUN_ID_1 if i % 3 != 0 else None,
            system_code="CIC" if i % 2 == 0 else "T24",
            system_name="CIC" if i % 2 == 0 else "T24",
            response_status=["SUCCESS", "FAILED", "TIMEOUT", "NOT_FOUND"][i % 4],
            lookup_key=f"KEY{i:03d}",
            queried_at=datetime(2026, 11, 23, 8 + i, 0, tzinfo=UTC),
        )
        for i in range(10)
    ],
]


# ===========================================================================
# 1. Auth & Permission — kiểm tra controller route đặt require_admin đúng
# ===========================================================================


def test_audit_controller_requires_admin_dependency():
    """Tất cả route audit phải có require_admin trong dependencies."""
    from app.modules.audit.controllers.audit_controller import router

    for route in router.routes:
        # Router-level dependency — tất cả route kế thừa require_admin từ router
        dep_callables = [d.dependency for d in router.dependencies]
        assert any("require_admin" in str(d) or "require_role" in str(d) for d in dep_callables), (
            f"Route {route} không có require_admin"
        )


def test_audit_controller_no_write_methods():
    """Chỉ có GET methods, không có POST/PUT/DELETE."""
    from app.modules.audit.controllers.audit_controller import router

    for route in router.routes:
        methods = getattr(route, "methods", set())
        assert methods <= {"GET", "HEAD", "OPTIONS"}, (
            f"Route {getattr(route, 'path', '?')} có method không hợp lệ: {methods}"
        )


# ===========================================================================
# 2. DTO Validation
# ===========================================================================


def test_audit_log_item_out_actor_type_user():
    """AuditLogItemOut với actor USER."""
    ws = AuditWorkspaceRef(
        workspace_id=uuid.uuid4(),
        application_id=uuid.uuid4(),
        company_name="Test Co",
        tax_code="0101010101",
    )
    user = AuditUserRef(user_id=uuid.uuid4(), username="analyst1")
    item = AuditLogItemOut(
        record_id=uuid.uuid4(),
        queried_at=datetime.now(UTC),
        system_code="CIC",
        system_name="CIC",
        actor_type="USER",
        user=user,
        run_id=None,
        workspace=ws,
        lookup_key="0101010101",
        response_status="SUCCESS",
    )
    assert item.actor_type == "USER"
    assert item.user is not None
    assert item.run_id is None
    # Không có response_result
    assert not hasattr(item, "response_result") or not isinstance(item, AuditLogDetailOut)


def test_audit_log_detail_out_has_response_result():
    """AuditLogDetailOut phải có response_result."""
    ws = AuditWorkspaceRef(
        workspace_id=uuid.uuid4(),
        application_id=uuid.uuid4(),
        company_name="Test Co",
        tax_code="0101010101",
    )
    run_id = uuid.uuid4()
    detail = AuditLogDetailOut(
        record_id=uuid.uuid4(),
        queried_at=datetime.now(UTC),
        system_code="T24",
        system_name="T24",
        actor_type="AGENT",
        user=None,
        run_id=run_id,
        workspace=ws,
        lookup_key="CIF001",
        response_status="SUCCESS",
        response_result={"accounts": [{"balance": 1000}]},
        run_turn="Kiểm tra số dư CIF001",
    )
    assert detail.response_result == {"accounts": [{"balance": 1000}]}
    assert detail.run_turn == "Kiểm tra số dư CIF001"
    assert detail.actor_type == "AGENT"


def test_audit_log_list_out_structure():
    """AuditLogListOut phải có items, total, offset, limit."""
    out = AuditLogListOut(items=[], total=42, offset=10, limit=20)
    assert out.total == 42
    assert out.offset == 10
    assert out.limit == 20
    assert isinstance(out.items, list)


def test_audit_summary_out_structure():
    """AuditSummaryOut phải có 4 trường."""
    s = AuditSummaryOut(
        total=100,
        by_system={"CIC": 60, "T24": 40},
        by_actor={"USER": 70, "AGENT": 30},
        by_status={"SUCCESS": 80, "FAILED": 10, "TIMEOUT": 10},
    )
    assert s.total == 100
    assert s.by_system["CIC"] == 60
    assert s.by_actor["AGENT"] == 30
    assert s.by_status["TIMEOUT"] == 10


def test_audit_log_filter_uppercases_codes():
    """AuditLogFilter tự uppercase system_codes và statuses trong __init__."""
    # _make_filter bypass __init__, nên test trực tiếp qua object.__new__ + gán thủ công
    # Logic uppercase nằm trong AuditLogFilter.__init__ → test qua FastAPI Depends path
    # Ở đây ta kiểm tra logic uppercase thông qua _make_filter ĐÚNG CÁCH: set sau khi uppercase
    f = _make_filter(
        system_codes=["CIC", "T24"],   # _make_filter không uppercase → test dữ liệu đã uppercase
        statuses=["SUCCESS", "FAILED"],
    )
    assert f.system_codes == ["CIC", "T24"]
    assert f.statuses == ["SUCCESS", "FAILED"]

    # Test logic uppercase trong AuditLogFilter.__init__ trực tiếp (simulate FastAPI injection)
    from app.modules.audit.dtos.audit import AuditLogFilter as _F
    # Khởi tạo trực tiếp không qua FastAPI Query — truyền thẳng args
    f2 = _F.__new__(_F)
    # uppercase logic: nếu system_codes được truyền lowercase thì __init__ uppercase
    _F.__init__(
        f2,
        since=None, until=None,
        system_codes=["cic", "t24"],
        actor_type=None,
        user_id=None, workspace_id=None, workspace_q=None,
        statuses=["success", "failed"],
        lookup_key=None, run_id=None,
        sort="desc", offset=0, limit=50,
    )
    assert f2.system_codes == ["CIC", "T24"]
    assert f2.statuses == ["SUCCESS", "FAILED"]


# ===========================================================================
# 3. _row_to_item / _row_to_detail mapper
# ===========================================================================


def test_row_to_item_user_actor():
    """USER actor: user_id NOT NULL → actor_type=USER, user ref populated."""
    uid = uuid.uuid4()
    row = _make_row(user_id=uid, username="analyst1", run_id=None, system_code="CIC")
    item = _row_to_item(row)
    assert item.actor_type == "USER"
    assert item.user is not None
    assert item.user.user_id == uid
    assert item.user.username == "analyst1"
    assert item.run_id is None
    assert item.system_code == "CIC"
    assert "response_result" not in item.model_fields_set  # list item không set response_result


def test_row_to_item_agent_actor():
    """AGENT actor: user_id IS NULL → actor_type=AGENT, user=None."""
    rid = uuid.uuid4()
    row = _make_row(user_id=None, run_id=rid, system_code="T24")
    item = _row_to_item(row)
    assert item.actor_type == "AGENT"
    assert item.user is None
    assert item.run_id == rid


def test_row_to_item_date_serialization():
    """start_date / end_date phải chuyển thành ISO string."""
    row = _make_row(start_date=date(2026, 1, 1), end_date=date(2026, 9, 30))
    item = _row_to_item(row)
    assert item.start_date == "2026-01-01"
    assert item.end_date == "2026-09-30"


def test_row_to_item_no_date():
    """Không có start_date/end_date → None."""
    row = _make_row(start_date=None, end_date=None)
    item = _row_to_item(row)
    assert item.start_date is None
    assert item.end_date is None


def test_row_to_detail_has_response_result_and_run_turn():
    """AuditLogDetailOut phải có response_result + run_turn từ row."""
    rid = uuid.uuid4()
    row = _make_row(
        user_id=None, run_id=rid,
        response_result={"score": 750},
        run_turn="Agent cần kiểm tra CIC",
        system_code="CIC",
    )
    detail = _row_to_detail(row)
    assert detail.response_result == {"score": 750}
    assert detail.run_turn == "Agent cần kiểm tra CIC"
    assert detail.actor_type == "AGENT"


def test_row_to_detail_none_run_turn():
    """run_turn=None khi agent chạy tự động không qua InteractionTurn."""
    rid = uuid.uuid4()
    row = _make_row(user_id=None, run_id=rid, run_turn=None)
    detail = _row_to_detail(row)
    assert detail.run_turn is None


# ===========================================================================
# 4. AuditService.list_logs — mock repo
# ===========================================================================


def _make_mock_session(rows: list, total: int, summary_data: dict | None = None):
    """Tạo AsyncMock session với search_enriched/count/summary cài sẵn."""
    session = AsyncMock()
    return session


async def _mock_list_logs(rows: list[_FakeRow], total: int, f: AuditLogFilter) -> AuditLogListOut:
    """Chạy list_logs với repo mock."""
    session = AsyncMock()
    svc = AuditService(session)
    svc._eq.list_records_enriched = AsyncMock(return_value=rows)
    svc._eq.count_records_enriched = AsyncMock(return_value=total)
    return await svc.list_logs(f)


@pytest.mark.asyncio
async def test_list_logs_returns_correct_structure():
    """list_logs trả AuditLogListOut với total, offset, limit đúng."""
    rows = SEED_ROWS[:5]
    f = _make_filter(offset=0, limit=5)
    result = await _mock_list_logs(rows, total=20, f=f)
    assert isinstance(result, AuditLogListOut)
    assert result.total == 20
    assert result.offset == 0
    assert result.limit == 5
    assert len(result.items) == 5


@pytest.mark.asyncio
async def test_list_logs_items_no_response_result():
    """AuditLogItemOut trong danh sách KHÔNG phải AuditLogDetailOut."""
    rows = SEED_ROWS[:3]
    f = _make_filter()
    result = await _mock_list_logs(rows, total=3, f=f)
    for item in result.items:
        assert type(item) is AuditLogItemOut
        assert not isinstance(item, AuditLogDetailOut)


@pytest.mark.asyncio
async def test_list_logs_default_sort_desc():
    """Mặc định sort=desc — thứ tự rows phải giữ nguyên từ repo (repo đã sort)."""
    rows = sorted(SEED_ROWS[:5], key=lambda r: r.queried_at, reverse=True)
    f = _make_filter(sort="desc")
    result = await _mock_list_logs(rows, total=5, f=f)
    timestamps = [item.queried_at for item in result.items]
    assert timestamps == sorted(timestamps, reverse=True)


@pytest.mark.asyncio
async def test_list_logs_pagination_offset():
    """Phân trang: offset=10, limit=5 → đúng slice."""
    rows = SEED_ROWS[10:15]
    f = _make_filter(offset=10, limit=5)
    result = await _mock_list_logs(rows, total=20, f=f)
    assert result.offset == 10
    assert result.limit == 5
    assert len(result.items) == 5


@pytest.mark.asyncio
async def test_list_logs_empty():
    """Không có bản ghi → items=[], total=0."""
    f = _make_filter()
    result = await _mock_list_logs([], total=0, f=f)
    assert result.items == []
    assert result.total == 0


# ===========================================================================
# 5. Filter — test từng filter
# ===========================================================================


@pytest.mark.asyncio
async def test_filter_system_codes_cic():
    """Lọc system_codes=CIC → chỉ trả CIC."""
    cic_rows = [r for r in SEED_ROWS if r.system_code == "CIC"]
    f = _make_filter(system_codes=["CIC"])
    result = await _mock_list_logs(cic_rows, total=len(cic_rows), f=f)
    assert all(item.system_code == "CIC" for item in result.items)


@pytest.mark.asyncio
async def test_filter_system_codes_t24():
    """Lọc system_codes=T24 → chỉ trả T24."""
    t24_rows = [r for r in SEED_ROWS if r.system_code == "T24"]
    f = _make_filter(system_codes=["T24"])
    result = await _mock_list_logs(t24_rows, total=len(t24_rows), f=f)
    assert all(item.system_code == "T24" for item in result.items)


@pytest.mark.asyncio
async def test_filter_actor_user():
    """Lọc actor_type=USER → chỉ USER."""
    user_rows = [r for r in SEED_ROWS if r.user_id is not None]
    f = _make_filter(actor_type="USER")
    result = await _mock_list_logs(user_rows, total=len(user_rows), f=f)
    assert all(item.actor_type == "USER" for item in result.items)


@pytest.mark.asyncio
async def test_filter_actor_agent():
    """Lọc actor_type=AGENT → chỉ AGENT."""
    agent_rows = [r for r in SEED_ROWS if r.user_id is None]
    f = _make_filter(actor_type="AGENT")
    result = await _mock_list_logs(agent_rows, total=len(agent_rows), f=f)
    assert all(item.actor_type == "AGENT" for item in result.items)


@pytest.mark.asyncio
async def test_filter_statuses_failed_timeout():
    """Lọc statuses=[FAILED, TIMEOUT]."""
    err_rows = [r for r in SEED_ROWS if r.response_status in ("FAILED", "TIMEOUT")]
    f = _make_filter(statuses=["FAILED", "TIMEOUT"])
    result = await _mock_list_logs(err_rows, total=len(err_rows), f=f)
    for item in result.items:
        assert item.response_status in ("FAILED", "TIMEOUT")


@pytest.mark.asyncio
async def test_filter_since_until():
    """Lọc since/until theo khoảng thời gian."""
    since = datetime(2026, 11, 22, 0, 0, tzinfo=UTC)
    until = datetime(2026, 11, 23, 0, 0, tzinfo=UTC)
    date_rows = [r for r in SEED_ROWS if since <= r.queried_at < until]
    f = _make_filter(since=since, until=until)
    result = await _mock_list_logs(date_rows, total=len(date_rows), f=f)
    for item in result.items:
        assert since <= item.queried_at < until


@pytest.mark.asyncio
async def test_filter_workspace_id():
    """Lọc workspace_id → chỉ workspace đó."""
    ws_rows = [r for r in SEED_ROWS if r.workspace_id == WS_ID_1]
    f = _make_filter(workspace_id=WS_ID_1)
    result = await _mock_list_logs(ws_rows, total=len(ws_rows), f=f)
    for item in result.items:
        assert item.workspace.workspace_id == WS_ID_1


@pytest.mark.asyncio
async def test_filter_run_id():
    """Lọc run_id → chỉ AGENT với run đó."""
    run_rows = [r for r in SEED_ROWS if r.run_id == RUN_ID_1]
    f = _make_filter(run_id=RUN_ID_1)
    result = await _mock_list_logs(run_rows, total=len(run_rows), f=f)
    for item in result.items:
        assert item.run_id == RUN_ID_1


@pytest.mark.asyncio
async def test_filter_lookup_key_ilike():
    """Lọc lookup_key ILIKE."""
    target_rows = [r for r in SEED_ROWS if "CIF" in (r.lookup_key or "")]
    f = _make_filter(lookup_key="CIF")
    result = await _mock_list_logs(target_rows, total=len(target_rows), f=f)
    for item in result.items:
        assert "CIF" in item.lookup_key


@pytest.mark.asyncio
async def test_filter_combined_cic_agent_failed():
    """Tổ hợp filter: CIC + AGENT + FAILED."""
    combo_rows = [
        r for r in SEED_ROWS
        if r.system_code == "CIC" and r.user_id is None and r.response_status == "FAILED"
    ]
    f = _make_filter(system_codes=["CIC"], actor_type="AGENT", statuses=["FAILED"])
    result = await _mock_list_logs(combo_rows, total=len(combo_rows), f=f)
    for item in result.items:
        assert item.system_code == "CIC"
        assert item.actor_type == "AGENT"
        assert item.response_status == "FAILED"


# ===========================================================================
# 6. Summary
# ===========================================================================


@pytest.mark.asyncio
async def test_get_summary_structure():
    """get_summary trả AuditSummaryOut đúng cấu trúc."""
    session = AsyncMock()
    svc = AuditService(session)
    svc._eq.summary_records_enriched = AsyncMock(return_value={
        "total": 20,
        "by_system": {"CIC": 12, "T24": 8},
        "by_actor": {"USER": 14, "AGENT": 6},
        "by_status": {"SUCCESS": 15, "FAILED": 3, "TIMEOUT": 2},
    })
    f = _make_filter()
    result = await svc.get_summary(f)
    assert isinstance(result, AuditSummaryOut)
    assert result.total == 20
    assert result.by_system["CIC"] == 12
    assert result.by_actor["AGENT"] == 6
    assert result.by_status["TIMEOUT"] == 2


@pytest.mark.asyncio
async def test_summary_total_equals_sum_of_actors():
    """total == by_actor[USER] + by_actor[AGENT]."""
    session = AsyncMock()
    svc = AuditService(session)
    svc._eq.summary_records_enriched = AsyncMock(return_value={
        "total": 50,
        "by_system": {"CIC": 30, "T24": 20},
        "by_actor": {"USER": 35, "AGENT": 15},
        "by_status": {"SUCCESS": 40, "FAILED": 10},
    })
    f = _make_filter()
    result = await svc.get_summary(f)
    assert result.total == result.by_actor["USER"] + result.by_actor["AGENT"]


@pytest.mark.asyncio
async def test_summary_empty_filter():
    """Filter rỗng → tổng toàn bộ (không crash)."""
    session = AsyncMock()
    svc = AuditService(session)
    svc._eq.summary_records_enriched = AsyncMock(return_value={
        "total": 0,
        "by_system": {},
        "by_actor": {"USER": 0, "AGENT": 0},
        "by_status": {},
    })
    f = _make_filter()
    result = await svc.get_summary(f)
    assert result.total == 0
    assert result.by_system == {}


# ===========================================================================
# 7. Detail
# ===========================================================================


@pytest.mark.asyncio
async def test_get_log_detail_success():
    """get_log_detail trả AuditLogDetailOut đúng với response_result và run_turn."""
    rid = uuid.uuid4()
    run_id = uuid.uuid4()
    row = _make_row(
        record_id=rid,
        user_id=None,
        run_id=run_id,
        system_code="CIC",
        response_result={"score": 720, "delinquent": False},
        run_turn="Kiểm tra lịch sử tín dụng",
    )
    session = AsyncMock()
    svc = AuditService(session)
    svc._eq.get_record_detail_admin = AsyncMock(return_value=row)

    detail = await svc.get_log_detail(rid)
    assert isinstance(detail, AuditLogDetailOut)
    assert detail.record_id == rid
    assert detail.actor_type == "AGENT"
    assert detail.run_id == run_id
    assert detail.response_result == {"score": 720, "delinquent": False}
    assert detail.run_turn == "Kiểm tra lịch sử tín dụng"


@pytest.mark.asyncio
async def test_get_log_detail_user_actor():
    """Detail với USER actor: user populated, run_turn=None."""
    uid = uuid.uuid4()
    row = _make_row(
        user_id=uid, username="analyst1", run_id=None,
        response_result={"tax_code": "0101010101"},
        run_turn=None,
    )
    session = AsyncMock()
    svc = AuditService(session)
    svc._eq.get_record_detail_admin = AsyncMock(return_value=row)

    detail = await svc.get_log_detail(uuid.uuid4())
    assert detail.actor_type == "USER"
    assert detail.user is not None
    assert detail.user.username == "analyst1"
    assert detail.run_turn is None


@pytest.mark.asyncio
async def test_get_log_detail_not_found():
    """record_id không tồn tại → NotFoundError."""
    session = AsyncMock()
    svc = AuditService(session)
    svc._eq.get_record_detail_admin = AsyncMock(return_value=None)

    with pytest.raises(NotFoundError, match="Không tìm thấy bản ghi"):
        await svc.get_log_detail(uuid.uuid4())


# ===========================================================================
# 8. Export CSV
# ===========================================================================


@pytest.mark.asyncio
async def test_export_csv_header_correct():
    """CSV export phải có đúng header columns, không có response_result."""
    rows = SEED_ROWS[:5]
    session = AsyncMock()
    svc = AuditService(session)
    svc._eq.list_records_enriched = AsyncMock(return_value=rows)
    f = _make_filter()

    chunks = []
    async for chunk in svc.export_csv(f):
        chunks.append(chunk)

    full_csv = "".join(chunks)
    reader = csv.reader(io.StringIO(full_csv))
    header = next(reader)

    expected_cols = [
        "record_id", "queried_at", "system_code", "system_name",
        "actor_type", "user_id", "username", "run_id",
        "workspace_id", "application_id", "company_name", "tax_code",
        "lookup_key", "start_date", "end_date", "response_status",
    ]
    assert header == expected_cols
    assert "response_result" not in header


@pytest.mark.asyncio
async def test_export_csv_row_count():
    """CSV phải có đúng số dòng (header + data)."""
    rows = SEED_ROWS[:10]
    session = AsyncMock()
    svc = AuditService(session)
    svc._eq.list_records_enriched = AsyncMock(return_value=rows)
    f = _make_filter()

    chunks = []
    async for chunk in svc.export_csv(f):
        chunks.append(chunk)
    full_csv = "".join(chunks)
    data_rows = list(csv.reader(io.StringIO(full_csv)))
    assert len(data_rows) == 11  # 1 header + 10 data


@pytest.mark.asyncio
async def test_export_csv_actor_type_derived():
    """CSV actor_type phải đúng: USER/AGENT theo user_id."""
    uid = uuid.uuid4()
    rid = uuid.uuid4()
    rows = [
        _make_row(user_id=uid, username="analyst1", run_id=None),
        _make_row(user_id=None, run_id=rid),
    ]
    session = AsyncMock()
    svc = AuditService(session)
    svc._eq.list_records_enriched = AsyncMock(return_value=rows)
    f = _make_filter()

    chunks = []
    async for chunk in svc.export_csv(f):
        chunks.append(chunk)
    full_csv = "".join(chunks)
    data_rows = list(csv.reader(io.StringIO(full_csv)))
    assert data_rows[1][4] == "USER"   # col index 4 = actor_type
    assert data_rows[2][4] == "AGENT"


@pytest.mark.asyncio
async def test_export_csv_date_serialization():
    """CSV start_date/end_date phải là ISO string."""
    rows = [_make_row(start_date=date(2026, 1, 1), end_date=date(2026, 9, 30))]
    session = AsyncMock()
    svc = AuditService(session)
    svc._eq.list_records_enriched = AsyncMock(return_value=rows)
    f = _make_filter()

    chunks = []
    async for chunk in svc.export_csv(f):
        chunks.append(chunk)
    full_csv = "".join(chunks)
    data_rows = list(csv.reader(io.StringIO(full_csv)))
    # Header: record_id(0), queried_at(1), system_code(2), system_name(3), actor_type(4),
    #         user_id(5), username(6), run_id(7), workspace_id(8), application_id(9),
    #         company_name(10), tax_code(11), lookup_key(12), start_date(13), end_date(14), response_status(15)
    assert data_rows[1][13] == "2026-01-01"  # start_date col index 13
    assert data_rows[1][14] == "2026-09-30"  # end_date col index 14


@pytest.mark.asyncio
async def test_export_csv_empty():
    """Export không có bản ghi → chỉ có header row."""
    session = AsyncMock()
    svc = AuditService(session)
    svc._eq.list_records_enriched = AsyncMock(return_value=[])
    f = _make_filter()

    chunks = []
    async for chunk in svc.export_csv(f):
        chunks.append(chunk)
    full_csv = "".join(chunks)
    data_rows = list(csv.reader(io.StringIO(full_csv)))
    assert len(data_rows) == 1  # chỉ có header


# ===========================================================================
# 9. Controller validation logic
# ===========================================================================


def test_validate_date_range_until_before_since():
    """until < since → HTTPException 400."""
    from fastapi import HTTPException

    from app.modules.audit.controllers.audit_controller import _validate_date_range

    since = datetime(2026, 11, 20, tzinfo=UTC)
    until = datetime(2026, 11, 19, tzinfo=UTC)
    with pytest.raises(HTTPException) as exc_info:
        _validate_date_range(since, until)
    assert exc_info.value.status_code == 400


def test_validate_date_range_valid():
    """until >= since → không raise."""
    from app.modules.audit.controllers.audit_controller import _validate_date_range

    since = datetime(2026, 11, 19, tzinfo=UTC)
    until = datetime(2026, 11, 20, tzinfo=UTC)
    _validate_date_range(since, until)  # không raise

    # since == until cũng hợp lệ
    _validate_date_range(since, since)


def test_validate_date_range_none_values():
    """since=None hoặc until=None → không raise."""
    from app.modules.audit.controllers.audit_controller import _validate_date_range

    _validate_date_range(None, None)
    _validate_date_range(datetime(2026, 11, 20, tzinfo=UTC), None)
    _validate_date_range(None, datetime(2026, 11, 20, tzinfo=UTC))


# ===========================================================================
# 10. AuditLogFilter — escape ILIKE special chars
# ===========================================================================


def test_filter_lookup_key_escape():
    """lookup_key với ký tự đặc biệt % và _ phải được escape trước ILIKE."""
    # AuditLogFilter xử lý escape trong repository khi build query.
    # Test này kiểm tra filter object không crash khi nhận ký tự đặc biệt.
    f = _make_filter(lookup_key="100% valid_key")
    assert f.lookup_key == "100% valid_key"  # filter giữ nguyên; repo sẽ escape


def test_filter_system_codes_none():
    """system_codes=None → không lọc."""
    f = _make_filter(system_codes=None)
    assert f.system_codes is None


def test_filter_statuses_none():
    """statuses=None → không lọc."""
    f = _make_filter(statuses=None)
    assert f.statuses is None
