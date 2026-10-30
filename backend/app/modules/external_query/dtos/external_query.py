from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from app.api.schemas import ORMModel
from app.core.enums import SourceSystemStatus


class ExternalSourceSystemOut(ORMModel):
    external_source_system_id: uuid.UUID
    system_name: str
    system_code: str
    description: str | None
    status: SourceSystemStatus


class ExternalQueryRecordOut(ORMModel):
    record_id: uuid.UUID
    workspace_id: uuid.UUID
    external_source_system_id: uuid.UUID
    user_id: uuid.UUID | None
    run_id: uuid.UUID | None
    lookup_key: str
    response_result: Any | None
    response_status: str | None
    queried_at: datetime
    start_date: date | None
    end_date: date | None
