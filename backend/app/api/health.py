"""/health (liveness) và /ready (readiness) - NFR-003.

Thành phần BẮT BUỘC (db, redis, storage) quyết định HTTP 200/503.
Thành phần TÙY CHỌN (llm, nguồn ngoài) chỉ báo trạng thái - một nguồn chết không làm hệ thống "not ready".
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.infrastructure.database import ping_database
from app.infrastructure.external import get_external_gateway
from app.infrastructure.llm_gateway import get_llm_gateway
from app.infrastructure.redis import ping_redis
from app.infrastructure.storage import get_storage

router = APIRouter(tags=["health"])


async def _check(fn: Callable[[], Awaitable[bool]], timeout: float = 3.0) -> str:
    try:
        return "ok" if await asyncio.wait_for(fn(), timeout) else "fail"
    except Exception as e:  # noqa: BLE001
        return f"fail: {type(e).__name__}"


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.get("/ready")
async def ready():
    gw = get_external_gateway()
    names = ["database", "redis", "storage", "llm", "dms", "cic", "t24", "los"]
    results = await asyncio.gather(
        _check(ping_database),
        _check(ping_redis),
        _check(get_storage().ping),
        _check(get_llm_gateway().ping),
        *[_check(gw.by_code(c).ping) for c in ("dms", "cic", "t24", "los")],
    )
    checks = dict(zip(names, results, strict=True))
    required_ok = all(checks[k] == "ok" for k in ("database", "redis", "storage"))
    return JSONResponse(
        {"status": "ready" if required_ok else "not_ready", "checks": checks},
        status_code=200 if required_ok else 503,
    )
