"""Gom router của các module. Thêm router của từng module vào đây khi implement."""
from fastapi import APIRouter

from app.api.health import router as health_router

# Router nghiệp vụ, prefix /api/v1
api_router = APIRouter(prefix="/api/v1")

# TODO: include router của các module, ví dụ:
# from app.modules.identity.controllers.auth_controller import router as auth_router
# api_router.include_router(auth_router, prefix="/auth", tags=["auth"])

# Health nằm ngoài /api/v1 (dùng cho healthcheck docker / nginx)
root_router = APIRouter()
root_router.include_router(health_router)
