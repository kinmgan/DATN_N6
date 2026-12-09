"""Task nền: sinh một section của trang thẩm định. Mỏng - nghiệp vụ ở generation_service."""

from __future__ import annotations

from typing import Any

from app.modules.appraisal.services.generation_service import generate_section
from app.workers.schemas import GenerateAppraisalPayload


async def generate_appraisal(ctx: dict[str, Any], payload: dict[str, Any]) -> None:
    job = GenerateAppraisalPayload.model_validate(payload)
    await generate_section(
        job.workspace_id,
        job.section_id,
        user_id=job.user_id,
        hint=job.hint,
        requested_by=job.requested_by,
    )
