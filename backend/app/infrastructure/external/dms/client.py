from __future__ import annotations

from uuid import UUID

from app.core.exceptions import ExternalSourceError
from app.infrastructure.external.base_client import BaseExternalClient
from app.infrastructure.external.schemas import DmsDocument


class HttpDmsClient(BaseExternalClient):
    system_code = "DMS"

    # TODO(ban): chỉnh path/field theo hợp đồng API DMS thật.
    async def list_documents(self, application_id: UUID) -> list[DmsDocument]:
        data = await self.get_json("/documents", params={"application_id": str(application_id)})
        return [DmsDocument.model_validate(x) for x in (data or [])]

    async def download(self, document_id: str) -> tuple[bytes, str]:
        resp = await self._request("GET", f"/documents/{document_id}/content")
        if resp.status_code >= 400:
            raise ExternalSourceError(self.system_code, f"Không tải được tài liệu {document_id}")
        return resp.content, resp.headers.get("content-type", "application/octet-stream")
