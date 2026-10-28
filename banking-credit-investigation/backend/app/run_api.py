"""Entrypoint 1: FastAPI.  Chạy: uvicorn app.run_api:app --host 0.0.0.0 --port 8000"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router, root_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestIdMiddleware, setup_logging
from app.infrastructure.database import dispose_engine
from app.infrastructure.observability.langfuse_client import flush_langfuse
from app.infrastructure.redis import close_redis
from app.infrastructure.storage.client import StorageClient

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging(settings.log_level)
    try:
        await StorageClient().ensure_buckets()
    except Exception as exc:  # noqa: BLE001  - không chặn khởi động nếu MinIO chưa sẵn sàng
        logger.warning("Không khởi tạo được bucket MinIO: %s", exc)
    logger.info("API started (env=%s)", settings.app_env)
    yield
    flush_langfuse()
    await close_redis()
    await dispose_engine()


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(root_router)
    app.include_router(api_router)
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.run_api:app", host="0.0.0.0", port=8000, reload=settings.app_env == "dev")
