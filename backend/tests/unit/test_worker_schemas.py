import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from pydantic import ValidationError

from app.infrastructure.redis import enqueue_job_payload
from app.workers.arq_worker import WorkerSettings
from app.workers.schemas import (
    IngestDocumentPayload,
    SyncDmsPayload,
    SyncLosPayload,
    TaskName,
)
from app.workers.tasks.sync_dms import sync_dms
from app.workers.tasks.sync_los import sync_los


def test_task_names_match_worker_settings():
    """Mọi TaskName trong schema phải khớp 1-1 với các hàm đăng ký trong WorkerSettings.functions."""
    registered = {fn.__name__ for fn in WorkerSettings.functions}
    defined = {t.value for t in TaskName}
    assert registered == defined


def test_ingest_document_payload_roundtrip_and_job_id():
    cid = uuid.uuid4()
    payload = IngestDocumentPayload(content_id=cid)
    assert payload.task_name == TaskName.INGEST_DOCUMENT
    assert payload.build_job_id() == f"ingest:{cid}"

    transport = payload.to_transport_dict()
    assert transport == {"content_id": str(cid), "force": False}

    restored = IngestDocumentPayload.model_validate(transport)
    assert restored == payload

    # force=True vẫn giữ job_id cố định để cron reap_stuck_ingests nhận diện job đang chờ trong queue,
    # đồng bật should_replace_result() để xóa arq:result cũ trước khi enqueue lại.
    forced = IngestDocumentPayload(content_id=cid, force=True)
    assert forced.build_job_id() == f"ingest:{cid}"
    assert forced.should_replace_result() is True
    assert payload.should_replace_result() is False


def test_payload_forbids_unknown_fields():
    with pytest.raises(ValidationError):
        IngestDocumentPayload.model_validate({"content_id": str(uuid.uuid4()), "unknown_field": 123})


def test_sync_payloads_job_ids_and_defaults():
    dms_default = SyncDmsPayload()
    assert dms_default.build_job_id() == "sync_dms:all"

    ws_id = uuid.uuid4()
    dms_ws = SyncDmsPayload(workspace_id=ws_id)
    assert dms_ws.build_job_id() == f"sync_dms:{ws_id}"
    assert dms_ws.should_replace_result() is False
    assert SyncDmsPayload.model_validate(dms_ws.to_transport_dict()) == dms_ws

    dms_forced = SyncDmsPayload(workspace_id=ws_id, force=True)
    assert dms_forced.build_job_id() == f"sync_dms:{ws_id}"
    assert dms_forced.should_replace_result() is True

    los_default = SyncLosPayload()
    assert los_default.build_job_id() == "sync_los:all"

    now = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    los_specific = SyncLosPayload(since=now, application_ref="LOS-2026-0001")
    assert los_specific.build_job_id() == "sync_los:LOS-2026-0001"
    assert SyncLosPayload.model_validate(los_specific.to_transport_dict()) == los_specific


async def test_enqueue_job_payload_dispatches_to_arq():
    cid = uuid.uuid4()
    payload = IngestDocumentPayload(content_id=cid)

    with (
        patch("app.infrastructure.redis.clear_arq_job_result", new_callable=AsyncMock) as mock_clear_res,
        patch("app.infrastructure.redis.enqueue_task", new_callable=AsyncMock) as mock_enqueue,
    ):
        await enqueue_job_payload(payload)
        mock_clear_res.assert_not_awaited()
        mock_enqueue.assert_awaited_once_with(
            "ingest_document",
            {"content_id": str(cid), "force": False},
            job_id=f"ingest:{cid}",
        )


async def test_enqueue_job_payload_force_clears_previous_result_and_keeps_job_id():
    cid = uuid.uuid4()
    payload = IngestDocumentPayload(content_id=cid, force=True)

    with (
        patch("app.infrastructure.redis.clear_arq_job_result", new_callable=AsyncMock) as mock_clear_res,
        patch("app.infrastructure.redis.enqueue_task", new_callable=AsyncMock) as mock_enqueue,
    ):
        await enqueue_job_payload(payload)
        mock_clear_res.assert_awaited_once_with(f"ingest:{cid}")
        mock_enqueue.assert_awaited_once_with(
            "ingest_document",
            {"content_id": str(cid), "force": True},
            job_id=f"ingest:{cid}",
        )


async def test_cron_and_payload_calls_for_sync_tasks():
    # Khi ARQ cron gọi: chỉ truyền ctx, không truyền payload
    await sync_dms({})
    await sync_los({})

    # Khi API đẩy job qua enqueue_job_payload: truyền dict payload
    ws_id = uuid.uuid4()
    await sync_dms({}, SyncDmsPayload(workspace_id=ws_id).to_transport_dict())
    await sync_los({}, SyncLosPayload(application_ref="LOS-01").to_transport_dict())


# ─────────────────────────────────────────────────────────────── W9: Unit tests điều phối Worker (mục 3.2)
from contextlib import asynccontextmanager  # noqa: E402
from types import SimpleNamespace  # noqa: E402
from unittest.mock import MagicMock  # noqa: E402

from arq.worker import Retry  # noqa: E402

from app.core.enums import WorkspaceStatus  # noqa: E402
from app.core.exceptions import (  # noqa: E402
    NotFoundError,
    OcrEngineUnavailableError,
    UnsupportedDocumentError,
)
from app.workers.tasks import ingest_document as ingest_mod  # noqa: E402


def _make_fake_session_scope(ws: SimpleNamespace, counts: tuple[int, int, int, int]):
    """Giả lập session_scope và get_workspace_document_counts cho _refresh_workspace_readiness."""
    fake_session = AsyncMock()
    scalars_result = MagicMock()
    scalars_result.all.return_value = [ws.workspace_id]
    fake_session.scalars.return_value = scalars_result
    fake_session.get.return_value = ws

    @asynccontextmanager
    async def _scope():
        yield fake_session

    return _scope, counts


async def test_refresh_workspace_readiness_still_processing(monkeypatch):
    """Kịch bản Đang xử lý (pending > 0): 1 INDEXED, 0 FAILED, 2 PENDING -> giữ CREATED, phát workspace_progress."""
    ws = SimpleNamespace(
        workspace_id=uuid.uuid4(),
        credit_application_id=uuid.uuid4(),
        title="Thẩm định Công ty A",
        status=WorkspaceStatus.CREATED,
    )
    scope, counts = _make_fake_session_scope(ws, (3, 1, 0, 2))
    published: list[dict] = []

    monkeypatch.setattr(ingest_mod, "session_scope", scope)
    monkeypatch.setattr(ingest_mod, "get_workspace_document_counts", AsyncMock(return_value=counts))
    monkeypatch.setattr(ingest_mod, "set_workspace_sync_state", AsyncMock())
    monkeypatch.setattr(
        ingest_mod, "publish_workspace_event", AsyncMock(side_effect=lambda ev: published.append(ev))
    )

    await ingest_mod._refresh_workspace_readiness(uuid.uuid4())

    assert ws.status == WorkspaceStatus.CREATED
    assert len(published) == 1
    assert published[0]["type"] == "workspace_progress"
    assert published[0]["pending_documents"] == 2
    assert published[0]["indexed_documents"] == 1


async def test_refresh_workspace_readiness_all_indexed(monkeypatch):
    """Kịch bản Hoàn tất 100% (pending == 0, indexed == 3, failed == 0) -> chuyển READY, has_failures = False."""
    ws = SimpleNamespace(
        workspace_id=uuid.uuid4(),
        credit_application_id=uuid.uuid4(),
        title="Thẩm định Công ty B",
        status=WorkspaceStatus.CREATED,
    )
    scope, counts = _make_fake_session_scope(ws, (3, 3, 0, 0))
    published: list[dict] = []

    monkeypatch.setattr(ingest_mod, "session_scope", scope)
    monkeypatch.setattr(ingest_mod, "get_workspace_document_counts", AsyncMock(return_value=counts))
    monkeypatch.setattr(ingest_mod, "set_workspace_sync_state", AsyncMock())
    monkeypatch.setattr(
        ingest_mod, "publish_workspace_event", AsyncMock(side_effect=lambda ev: published.append(ev))
    )

    await ingest_mod._refresh_workspace_readiness(uuid.uuid4())

    assert ws.status == WorkspaceStatus.READY
    assert len(published) == 1
    assert published[0]["type"] == "workspace_ready"
    assert published[0]["workspace_status"] == WorkspaceStatus.READY.value
    assert published[0]["has_failures"] is False
    assert published[0]["error_message"] is None


async def test_refresh_workspace_readiness_partial_failure_fail_soft(monkeypatch):
    """Kịch bản Lỗi một phần — Fail-Soft (pending == 0, indexed == 2, failed == 1) -> vẫn lên READY, has_failures = True."""
    ws = SimpleNamespace(
        workspace_id=uuid.uuid4(),
        credit_application_id=uuid.uuid4(),
        title="Thẩm định Công ty C",
        status=WorkspaceStatus.CREATED,
    )
    scope, counts = _make_fake_session_scope(ws, (3, 2, 1, 0))
    published: list[dict] = []

    monkeypatch.setattr(ingest_mod, "session_scope", scope)
    monkeypatch.setattr(ingest_mod, "get_workspace_document_counts", AsyncMock(return_value=counts))
    monkeypatch.setattr(ingest_mod, "set_workspace_sync_state", AsyncMock())
    monkeypatch.setattr(
        ingest_mod, "publish_workspace_event", AsyncMock(side_effect=lambda ev: published.append(ev))
    )

    await ingest_mod._refresh_workspace_readiness(uuid.uuid4())

    assert ws.status == WorkspaceStatus.READY
    assert len(published) == 1
    assert published[0]["type"] == "workspace_ready"
    assert published[0]["has_failures"] is True
    assert "1 tài liệu lỗi" in (published[0]["error_message"] or "")


async def test_refresh_workspace_readiness_total_failure(monkeypatch):
    """Kịch bản Lỗi toàn bộ — Total Failure (pending == 0, indexed == 0, failed == 3) -> giữ CREATED, phát workspace_failed."""
    ws = SimpleNamespace(
        workspace_id=uuid.uuid4(),
        credit_application_id=uuid.uuid4(),
        title="Thẩm định Công ty D",
        status=WorkspaceStatus.CREATED,
    )
    scope, counts = _make_fake_session_scope(ws, (3, 0, 3, 0))
    published: list[dict] = []

    monkeypatch.setattr(ingest_mod, "session_scope", scope)
    monkeypatch.setattr(ingest_mod, "get_workspace_document_counts", AsyncMock(return_value=counts))
    monkeypatch.setattr(ingest_mod, "set_workspace_sync_state", AsyncMock())
    monkeypatch.setattr(
        ingest_mod, "publish_workspace_event", AsyncMock(side_effect=lambda ev: published.append(ev))
    )

    await ingest_mod._refresh_workspace_readiness(uuid.uuid4())

    assert ws.status == WorkspaceStatus.CREATED
    assert len(published) == 1
    assert published[0]["type"] == "workspace_failed"
    assert published[0]["workspace_status"] == WorkspaceStatus.CREATED.value
    assert "3/3" in (published[0]["error_message"] or "")


async def test_ingest_document_transient_error_triggers_arq_retry(monkeypatch):
    """Khi gặp lỗi tạm thời (OcrEngineUnavailableError) ở job_try=1 < MAX_TRIES -> ném arq.Retry(defer=30)."""
    cid = uuid.uuid4()

    @asynccontextmanager
    async def _fake_scope():
        yield AsyncMock()

    class _FailingIngestionService:
        def __init__(self, _session):
            pass

        async def ingest(self, *_args, **_kwargs):
            raise OcrEngineUnavailableError("PaddleOCR model temporarily busy")

    mock_set_err = AsyncMock()
    mock_mark_failed = AsyncMock()

    monkeypatch.setattr(ingest_mod, "session_scope", _fake_scope)
    monkeypatch.setattr(ingest_mod, "IngestionService", _FailingIngestionService)
    monkeypatch.setattr(ingest_mod, "_set_heartbeat", AsyncMock())
    monkeypatch.setattr(ingest_mod, "_clear_heartbeat", AsyncMock())
    monkeypatch.setattr(ingest_mod, "set_document_error", mock_set_err)
    monkeypatch.setattr(ingest_mod, "_mark_failed", mock_mark_failed)
    monkeypatch.setattr(ingest_mod, "_refresh_workspace_readiness", AsyncMock())

    with pytest.raises(Retry) as exc_info:
        await ingest_mod.ingest_document({"job_try": 1}, {"content_id": str(cid), "force": False})

    assert exc_info.value.defer_score == 30 * 1000  # arq Retry defer=30s -> 30_000 ms
    mock_set_err.assert_awaited_once()
    mock_mark_failed.assert_not_awaited()


@pytest.mark.parametrize(
    "permanent_exc",
    [
        UnsupportedDocumentError("Định dạng file ZIP không hỗ trợ"),
        NotFoundError("Không tìm thấy content_id"),
    ],
)
async def test_ingest_document_permanent_error_marks_failed_without_retry(monkeypatch, permanent_exc):
    """Khi gặp lỗi vĩnh viễn (UnsupportedDocumentError / NotFoundError) -> đánh dấu FAILED ngay, không Retry."""
    cid = uuid.uuid4()

    @asynccontextmanager
    async def _fake_scope():
        yield AsyncMock()

    class _PermanentFailIngestionService:
        def __init__(self, _session):
            pass

        async def ingest(self, *_args, **_kwargs):
            raise permanent_exc

    mock_set_err = AsyncMock()
    mock_mark_failed = AsyncMock()
    mock_refresh = AsyncMock()

    monkeypatch.setattr(ingest_mod, "session_scope", _fake_scope)
    monkeypatch.setattr(ingest_mod, "IngestionService", _PermanentFailIngestionService)
    monkeypatch.setattr(ingest_mod, "_set_heartbeat", AsyncMock())
    monkeypatch.setattr(ingest_mod, "_clear_heartbeat", AsyncMock())
    monkeypatch.setattr(ingest_mod, "set_document_error", mock_set_err)
    monkeypatch.setattr(ingest_mod, "_mark_failed", mock_mark_failed)
    monkeypatch.setattr(ingest_mod, "_refresh_workspace_readiness", mock_refresh)

    result = await ingest_mod.ingest_document({"job_try": 1}, {"content_id": str(cid), "force": False})
    assert result == 0
    mock_set_err.assert_awaited_once()
    mock_mark_failed.assert_awaited_once_with(cid)
    mock_refresh.assert_awaited_once_with(cid)


async def test_reap_stuck_ingests_marks_inactive_candidates_failed(monkeypatch):
    """Cron Reaper: tài liệu PENDING/TEXT_EXTRACTED quá hạn và mất heartbeat Redis -> chuyển FAILED & refresh workspace."""
    stuck_cid = uuid.uuid4()
    active_cid = uuid.uuid4()

    fake_session = AsyncMock()
    scalars_res = MagicMock()
    scalars_res.all.return_value = [stuck_cid, active_cid]
    fake_session.scalars.return_value = scalars_res

    @asynccontextmanager
    async def _fake_scope():
        yield fake_session

    async def _fake_is_active(cid: uuid.UUID) -> bool:
        return cid == active_cid

    mock_set_err = AsyncMock()
    mock_mark_failed = AsyncMock()
    mock_refresh = AsyncMock()

    monkeypatch.setattr(ingest_mod, "session_scope", _fake_scope)
    monkeypatch.setattr(ingest_mod, "_is_ingest_active", _fake_is_active)
    monkeypatch.setattr(ingest_mod, "set_document_error", mock_set_err)
    monkeypatch.setattr(ingest_mod, "_mark_failed", mock_mark_failed)
    monkeypatch.setattr(ingest_mod, "_refresh_workspace_readiness", mock_refresh)

    reaped = await ingest_mod.reap_stuck_ingests({})
    assert reaped == 1
    mock_set_err.assert_awaited_once_with(
        stuck_cid, "Tiến trình xử lý bị gián đoạn. Vui lòng nhấn Thử lại."
    )
    mock_mark_failed.assert_awaited_once_with(stuck_cid)
    mock_refresh.assert_awaited_once_with(stuck_cid)


