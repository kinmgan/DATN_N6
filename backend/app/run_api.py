"""Entrypoint 1: FastAPI.  `uvicorn app.run_api:app` (xem Makefile: make run-api)."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.router import api_router
from app.core.config import get_settings
from app.core.exceptions import install_exception_handlers
from app.core.logging import RequestIdMiddleware, configure_logging
from app.infrastructure.database import dispose_engine
from app.infrastructure.external import get_external_gateway
from app.infrastructure.observability import get_telemetry
from app.infrastructure.redis import close_redis
from app.infrastructure.storage import get_storage
from app.modules import registry as _registry  # noqa: F401


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    configure_logging(s.log_level, s.log_json)
    try:
        await get_storage().ensure_bucket()
    except Exception:  # MinIO chưa sẵn sàng không được chặn API khởi động (xem /ready)
        import logging

        logging.getLogger(__name__).exception("ensure_bucket_failed")
    # Khởi tạo client telemetry (Langfuse) lúc khởi động, ngoài event loop: nếu để lazy thì lượt hỏi đầu tiên
    # phải chờ ~2s trước khi phát sự kiện đầu tiên (vi phạm NFR-001).
    try:
        await asyncio.to_thread(get_telemetry)
    except Exception:
        import logging

        logging.getLogger(__name__).exception("telemetry_warmup_failed")
    yield
    await get_external_gateway().aclose()
    get_telemetry().shutdown()
    await close_redis()
    await dispose_engine()


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title=s.app_name, debug=s.debug, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-Total-Count"],
    )
    app.add_middleware(RequestIdMiddleware)
    install_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(api_router, prefix=s.api_prefix)
    return app


app = create_app()
