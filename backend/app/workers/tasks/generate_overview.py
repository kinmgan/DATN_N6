"""Task nền: sinh các section Overview của một workspace. Mỏng - nghiệp vụ ở overview_service."""

from __future__ import annotations

import logging
from typing import Any

from app.modules.overview.services.overview_service import run_generation
from app.workers.schemas import GenerateOverviewPayload

logger = logging.getLogger(__name__)


async def generate_overview(ctx: dict[str, Any], payload: dict[str, Any]) -> None:
    job = GenerateOverviewPayload.model_validate(payload)
    await run_generation(job.workspace_id, job.section_ids, job.user_id)
