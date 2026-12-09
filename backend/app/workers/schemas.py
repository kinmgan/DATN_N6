"""Contract (Schema gói tin) giữa FastAPI (Producer) và ARQ Worker (Consumer)."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict


class TaskName(StrEnum):
    """Tên hàm đăng ký trong `WorkerSettings.functions`."""

    INGEST_DOCUMENT = "ingest_document"
    SYNC_DMS = "sync_dms"
    SYNC_LOS = "sync_los"
    GENERATE_OVERVIEW = "generate_overview"
    GENERATE_APPRAISAL = "generate_appraisal"


class BaseJobPayload(BaseModel):
    """Lớp cơ sở cho mọi gói tin đẩy vào hàng đợi ARQ."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    task_name: ClassVar[TaskName]

    def build_job_id(self) -> str | None:
        """Mã job_id cố định giúp ARQ chống enqueue trùng khi job đang chờ/chạy."""
        return None

    def to_transport_dict(self) -> dict[str, Any]:
        """Serialize sang dict thuần JSON-safe trước khi đưa qua Redis."""
        return self.model_dump(mode="json")


class IngestDocumentPayload(BaseJobPayload):
    """Gói tin yêu cầu OCR -> chunk -> embed tài liệu (`document_contents`)."""

    task_name: ClassVar[TaskName] = TaskName.INGEST_DOCUMENT

    content_id: uuid.UUID
    force: bool = False

    def build_job_id(self) -> str | None:
        if self.force:
            return None
        return f"ingest:{self.content_id}"


class SyncDmsPayload(BaseJobPayload):
    """Gói tin đồng bộ tài liệu từ DMS vào workspace (chạy toàn bộ qua cron hoặc chỉ định hồ sơ)."""

    task_name: ClassVar[TaskName] = TaskName.SYNC_DMS

    workspace_id: uuid.UUID | None = None
    application_id: uuid.UUID | None = None
    triggered_by: uuid.UUID | None = None
    force: bool = False

    def build_job_id(self) -> str | None:
        if self.force:
            return None
        target = self.workspace_id or self.application_id or "all"
        return f"sync_dms:{target}"


class SyncLosPayload(BaseJobPayload):
    """Gói tin đồng bộ hồ sơ vay từ LOS (chạy định kỳ qua cron hoặc đồng bộ chỉ định)."""

    task_name: ClassVar[TaskName] = TaskName.SYNC_LOS

    since: datetime | None = None
    application_ref: str | None = None
    triggered_by: uuid.UUID | None = None

    def build_job_id(self) -> str | None:
        target = self.application_ref or "all"
        return f"sync_los:{target}"



class GenerateOverviewPayload(BaseJobPayload):
    """Gói tin sinh (hoặc sinh lại) các section Overview của một workspace.

    `job_key`: khóa chống trùng. Sinh tự động khi READY dùng `"auto"` (ARQ giữ kết quả job nên không sinh lại
    lần hai); sinh thủ công dùng khóa theo cụm thời gian ngắn để chặn bấm đúp nhưng vẫn cho cập nhật lại sau đó.
    """

    task_name: ClassVar[TaskName] = TaskName.GENERATE_OVERVIEW

    workspace_id: uuid.UUID
    section_ids: list[uuid.UUID]
    user_id: uuid.UUID
    job_key: str | None = None

    def build_job_id(self) -> str | None:
        if self.job_key is None:
            return None
        return f"overview:{self.workspace_id}:{self.job_key}"


class GenerateAppraisalPayload(BaseJobPayload):
    """Gói tin sinh (hoặc sinh lại) MỘT section của trang thẩm định.

    Mỗi section một job để không vượt `worker_job_timeout` và để việc nạp tài liệu chen được giữa các section.
    `job_key`: khóa chống trùng, `"auto"` cho lần sinh tự động khi READY.
    `requested_by` trống = hệ thống tự sinh; `hint` None = giữ chỉ dẫn cũ, "" = bỏ chỉ dẫn.
    """

    task_name: ClassVar[TaskName] = TaskName.GENERATE_APPRAISAL

    workspace_id: uuid.UUID
    section_id: uuid.UUID
    user_id: uuid.UUID
    requested_by: uuid.UUID | None = None
    hint: str | None = None
    job_key: str | None = None

    def build_job_id(self) -> str | None:
        if self.job_key is None:
            return None
        return f"appraisal:{self.workspace_id}:{self.section_id}:{self.job_key}"
