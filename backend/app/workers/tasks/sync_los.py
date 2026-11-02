"""Task: polling LOS nếu LOS không đẩy webhook (UC-01). TODO(ban)."""

from __future__ import annotations

import logging
from typing import Any

from app.workers.schemas import SyncLosPayload

logger = logging.getLogger(__name__)


async def sync_los(ctx: dict[str, Any], payload: dict[str, Any] | None = None) -> None:
    job = SyncLosPayload.model_validate(payload) if payload is not None else SyncLosPayload()
    # TODO(ban): gateway.los.list_applications(since=...) -> CreditService (upsert) -> WorkspaceService.
    logger.info("sync_los: chưa cài đặt", extra={"payload": job.to_transport_dict()})
