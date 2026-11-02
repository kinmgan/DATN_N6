"""Task: đồng bộ tài liệu hồ sơ vay từ DMS vào workspace (UC-05b). TODO(ban)."""

from __future__ import annotations

import logging
from typing import Any

from app.workers.schemas import SyncDmsPayload

logger = logging.getLogger(__name__)


async def sync_dms(ctx: dict[str, Any], payload: dict[str, Any] | None = None) -> None:
    job = SyncDmsPayload.model_validate(payload) if payload is not None else SyncDmsPayload()
    # TODO(ban): gateway.dms.list_documents/download -> ContentService.store_file ->
    # source_documents -> ContentService.enqueue_ingest(content_id).
    logger.info("sync_dms: chưa cài đặt", extra={"payload": job.to_transport_dict()})
