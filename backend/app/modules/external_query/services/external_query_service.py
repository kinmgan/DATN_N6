from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, NotFoundError
from app.infrastructure.external import ExternalGateway, get_external_gateway
from app.modules.external_query.models import ExternalQueryRecord
from app.modules.external_query.repositories.external_query_repository import (
    ExternalQueryRecordRepository,
    ExternalSourceSystemRepository,
)


class ExternalQueryService:
    def __init__(self, session: AsyncSession, gateway: ExternalGateway | None = None):
        self.systems = ExternalSourceSystemRepository(session)
        self.records = ExternalQueryRecordRepository(session)
        self.gateway = gateway or get_external_gateway()

    async def record_query(
        self,
        *,
        workspace_id: uuid.UUID,
        system_code: str,
        lookup_key: str,
        user_id: uuid.UUID | None = None,
        run_id: uuid.UUID | None = None,
        response_result: Any = None,
        response_status: str = "SUCCESS",
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> ExternalQueryRecord:
        """Ghi 1 dòng nhật ký (append-only). MỌI lần gọi nguồn ngoài - kể cả lỗi/timeout - phải đi qua đây
        để trích dẫn (citation_references.external_query_record_id) và kiểm toán (UC-04) truy vết được.

        Đúng một trong user_id / run_id (ràng buộc CHECK ở DB).
        """
        if (user_id is None) == (run_id is None):
            raise BadRequestError("Cần đúng một trong user_id hoặc run_id")
        system = await self.systems.get_by_code(system_code)
        if system is None:
            raise NotFoundError(f"Chưa đăng ký hệ thống nguồn {system_code} (chạy `make seed`)")
        return await self.records.add(
            ExternalQueryRecord(
                workspace_id=workspace_id,
                external_source_system_id=system.external_source_system_id,
                user_id=user_id,
                run_id=run_id,
                lookup_key=lookup_key,
                response_result=response_result,
                response_status=response_status,
                start_date=start_date,
                end_date=end_date,
            )
        )

    async def list_records(self, **filters: Any) -> list[ExternalQueryRecord]:
        return await self.records.search(**filters)

    # TODO(ban): UC-05 tra cứu CIC/T24/DMS: gọi self.gateway.<hệ thống>, bắt ExternalSourceError (NFR-003),
    # rồi record_query(...) với response_status SUCCESS | FAILED | TIMEOUT.
