"""Task: đồng bộ tài liệu hồ sơ vay từ DMS vào workspace (UC-05b). TODO(ban)."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


async def sync_dms(ctx: dict[str, Any]) -> None:
    # TODO(ban): gateway.dms.list_documents/download -> ContentService.store_file ->
    # source_documents -> enqueue ingest_document.
    logger.info("sync_dms: chưa cài đặt")
