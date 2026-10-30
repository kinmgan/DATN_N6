from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

# TODO(ban): UC-03 (admin) upload tài liệu tri thức -> ContentService.store_file ->
# commit -> ContentService.enqueue_ingest(content_id); danh mục, phiên bản, tìm kiếm.
