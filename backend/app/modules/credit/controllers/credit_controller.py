from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/credit", tags=["credit"])

# TODO(ban): UC-01 endpoint webhook/đồng bộ hồ sơ từ LOS.
