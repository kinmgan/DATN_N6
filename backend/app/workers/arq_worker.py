"""WorkerSettings: Redis connection, danh sách task, cron. Lớp mỏng - nghiệp vụ nằm ở service."""

from __future__ import annotations

import logging
from typing import Any

from arq import cron

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.infrastructure.database import dispose_engine
from app.infrastructure.redis import get_arq_redis_settings
from app.infrastructure.storage import get_storage
from app.modules import registry as _registry  # noqa: F401
from app.workers.tasks.generate_overview import generate_overview
from app.workers.tasks.ingest_document import ingest_document, reap_stuck_ingests
from app.workers.tasks.sync_dms import sync_dms
from app.workers.tasks.sync_los import sync_los

logger = logging.getLogger(__name__)
_s = get_settings()


def _patch_paddle_mkldnn_compat() -> None:
    """Ngăn lỗi oneDNN/PIR của Paddle 3.3.x trên model `PP-OCRv5_server_det` khi bật `OCR_ENABLE_MKLDNN=true`."""
    try:
        from paddlex.inference.models.runners.paddle_static.config.blocklists import MKLDNN_BLOCKLIST

        if "PP-OCRv5_server_det" not in MKLDNN_BLOCKLIST:
            MKLDNN_BLOCKLIST.append("PP-OCRv5_server_det")
    except Exception:  # noqa: BLE001
        pass


async def startup(ctx: dict[str, Any]) -> None:
    configure_logging(_s.log_level, _s.log_json)
    _patch_paddle_mkldnn_compat()
    await get_storage().ensure_bucket()
    logger.info(
        "worker_started",
        extra={
            "max_jobs": _s.worker_max_jobs,
            "job_timeout": _s.worker_job_timeout_seconds,
            "ocr_dpi": _s.ocr_render_dpi,
            "ocr_max_side": _s.ocr_max_image_side,
            "ocr_mkldnn": _s.ocr_enable_mkldnn,
        },
    )


async def shutdown(ctx: dict[str, Any]) -> None:
    await dispose_engine()


class WorkerSettings:
    functions = [ingest_document, sync_los, sync_dms, generate_overview]
    cron_jobs = [
        cron(reap_stuck_ingests, minute={2, 17, 32, 47}, run_at_startup=False),
        *(
            [
                cron(sync_los, minute={0, 15, 30, 45}, run_at_startup=False),
                cron(sync_dms, minute={5, 20, 35, 50}, run_at_startup=False),
            ]
            if _s.worker_enable_sync_cron
            else []
        ),
    ]
    redis_settings = get_arq_redis_settings()
    on_startup = startup
    on_shutdown = shutdown
    max_jobs = _s.worker_max_jobs
    job_timeout = _s.worker_job_timeout_seconds
    max_tries = 3
    keep_result = 3600
