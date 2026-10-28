"""Health / readiness endpoints (NFR-003)."""
import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.infrastructure.database import check_database
from app.infrastructure.redis import check_redis

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    """Liveness: tiến trình còn sống."""
    return {"status": "ok"}


@router.get("/ready")
async def ready() -> JSONResponse:
    """Readiness: kiểm tra phụ thuộc hạ tầng cốt lõi."""
    checks: dict[str, str] = {}
    for name, fn in (("database", check_database), ("redis", check_redis)):
        try:
            await fn()
            checks[name] = "ok"
        except Exception as exc:  # noqa: BLE001
            logger.warning("Readiness check %s failed: %s", name, exc)
            checks[name] = "fail"
    ok = all(v == "ok" for v in checks.values())
    return JSONResponse(status_code=200 if ok else 503, content={"status": "ready" if ok else "not_ready", "checks": checks})
