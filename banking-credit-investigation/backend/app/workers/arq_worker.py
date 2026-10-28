"""ARQ WorkerSettings: Redis connection, danh sách task, cron. Lớp mỏng - chỉ gọi service/infrastructure."""
import logging
from typing import Any

from arq.connections import RedisSettings

from app.core.config import settings
from app.core.logging import setup_logging
from app.infrastructure.database import dispose_engine
from app.workers.tasks.ingest_document import ingest_document
from app.workers.tasks.sync_dms import sync_dms
from app.workers.tasks.sync_los import sync_los

logger = logging.getLogger(__name__)


async def startup(ctx: dict[str, Any]) -> None:
    setup_logging(settings.log_level)
    logger.info("Worker started")


async def shutdown(ctx: dict[str, Any]) -> None:
    await dispose_engine()
    logger.info("Worker stopped")


class WorkerSettings:
    functions = [ingest_document, sync_los, sync_dms]
    cron_jobs: list = []  # TODO: ví dụ cron(sync_los, minute={0, 15, 30, 45})
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings(
        host=settings.redis_host, port=settings.redis_port, database=settings.redis_db
    )
    max_jobs = 5
    job_timeout = 600
