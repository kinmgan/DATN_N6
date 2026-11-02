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

    # force=True bỏ job_id cố định để cho phép đẩy lại job ngay lập tức
    forced = IngestDocumentPayload(content_id=cid, force=True)
    assert forced.build_job_id() is None


def test_payload_forbids_unknown_fields():
    with pytest.raises(ValidationError):
        IngestDocumentPayload.model_validate({"content_id": str(uuid.uuid4()), "unknown_field": 123})


def test_sync_payloads_job_ids_and_defaults():
    dms_default = SyncDmsPayload()
    assert dms_default.build_job_id() == "sync_dms:all"

    ws_id = uuid.uuid4()
    dms_ws = SyncDmsPayload(workspace_id=ws_id)
    assert dms_ws.build_job_id() == f"sync_dms:{ws_id}"
    assert SyncDmsPayload.model_validate(dms_ws.to_transport_dict()) == dms_ws

    los_default = SyncLosPayload()
    assert los_default.build_job_id() == "sync_los:all"

    now = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    los_specific = SyncLosPayload(since=now, application_ref="LOS-2026-0001")
    assert los_specific.build_job_id() == "sync_los:LOS-2026-0001"
    assert SyncLosPayload.model_validate(los_specific.to_transport_dict()) == los_specific


async def test_enqueue_job_payload_dispatches_to_arq():
    cid = uuid.uuid4()
    payload = IngestDocumentPayload(content_id=cid)

    with patch("app.infrastructure.redis.enqueue_task", new_callable=AsyncMock) as mock_enqueue:
        await enqueue_job_payload(payload)
        mock_enqueue.assert_awaited_once_with(
            "ingest_document",
            {"content_id": str(cid), "force": False},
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

