"""Task: polling LOS nếu LOS không đẩy webhook (UC-01). TODO(ban)."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


async def sync_los(ctx: dict[str, Any]) -> None:
    # TODO(ban): gateway.los.list_applications(since=...) -> CreditService (upsert) -> WorkspaceService.
    logger.info("sync_los: chưa cài đặt")
