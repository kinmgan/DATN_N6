"""Task nền: sinh một section của trang thẩm định. Mỏng - nghiệp vụ ở generation_service.

Sau mỗi lần sinh (kể cả lỗi) gọi `advance_phases` để xếp hàng pha kế tiếp của luồng thẩm định.
"""

from __future__ import annotations

from typing import Any

from app.modules.appraisal.services.flow import advance_phases
from app.modules.appraisal.services.generation_service import generate_section
from app.workers.schemas import GenerateAppraisalPayload


async def generate_appraisal(ctx: dict[str, Any], payload: dict[str, Any]) -> None:
    job = GenerateAppraisalPayload.model_validate(payload)
    try:
        await generate_section(
            job.workspace_id,
            job.section_id,
            user_id=job.user_id,
            hint=job.hint,
            requested_by=job.requested_by,
        )
    finally:
        await advance_phases(job.workspace_id)
