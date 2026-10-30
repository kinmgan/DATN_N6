"""Hợp đồng (Protocol) của 4 nguồn ngoài - client thật và mock đều tuân theo. Toàn bộ CHỈ ĐỌC."""

from __future__ import annotations

from datetime import date
from typing import Protocol
from uuid import UUID

from app.infrastructure.external.schemas import CicReport, DmsDocument, LosApplication, T24Account


class LosClient(Protocol):
    system_code: str

    async def get_application(self, application_id: UUID) -> LosApplication | None: ...
    async def list_applications(self, since: date | None = None) -> list[LosApplication]: ...
    async def ping(self) -> bool: ...


class CicClient(Protocol):
    system_code: str

    async def get_credit_report(self, tax_code: str) -> CicReport | None: ...
    async def ping(self) -> bool: ...


class T24Client(Protocol):
    system_code: str

    async def get_accounts(self, cif_code: str, start: date | None = None, end: date | None = None) -> list[T24Account]: ...
    async def ping(self) -> bool: ...


class DmsClient(Protocol):
    system_code: str

    async def list_documents(self, application_id: UUID) -> list[DmsDocument]: ...
    async def download(self, document_id: str) -> tuple[bytes, str]:
        """Trả (nội dung, mime_type)."""
        ...

    async def ping(self) -> bool: ...
