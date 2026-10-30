from __future__ import annotations

from uuid import UUID

from app.core.exceptions import ExternalSourceError
from app.infrastructure.external.mock_data import load_seed
from app.infrastructure.external.schemas import DmsDocument


class MockDmsClient:
    """Mock DMS: tài liệu là text mô phỏng (`content_text`) nên `download` trả text/plain."""

    system_code = "DMS"

    async def list_documents(self, application_id: UUID) -> list[DmsDocument]:
        return [
            DmsDocument.model_validate({**d, "mime_type": "text/plain"})
            for d in load_seed("dms/documents.json")
            if d["application_id"] == str(application_id)
        ]

    async def download(self, document_id: str) -> tuple[bytes, str]:
        for d in load_seed("dms/documents.json"):
            if d["document_id"] == document_id:
                return d.get("content_text", "").encode("utf-8"), "text/plain"
        raise ExternalSourceError(self.system_code, f"Không có tài liệu {document_id}")

    async def ping(self) -> bool:
        return True
