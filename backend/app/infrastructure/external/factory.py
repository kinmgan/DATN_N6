"""Chọn client mock/real cho từng hệ thống theo cấu hình (EXTERNAL_MODE / EXTERNAL_MODE_<SYS>)."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.core.config import get_settings
from app.infrastructure.external.cic.client import HttpCicClient
from app.infrastructure.external.cic.mock_client import MockCicClient
from app.infrastructure.external.dms.client import HttpDmsClient
from app.infrastructure.external.dms.mock_client import MockDmsClient
from app.infrastructure.external.interfaces import CicClient, DmsClient, LosClient, T24Client
from app.infrastructure.external.los.client import HttpLosClient
from app.infrastructure.external.los.mock_client import MockLosClient
from app.infrastructure.external.t24.client import HttpT24Client
from app.infrastructure.external.t24.mock_client import MockT24Client


@dataclass
class ExternalGateway:
    dms: DmsClient
    cic: CicClient
    t24: T24Client
    los: LosClient

    def by_code(self, system_code: str):
        return getattr(self, system_code.lower())

    async def aclose(self) -> None:
        for c in (self.dms, self.cic, self.t24, self.los):
            close = getattr(c, "aclose", None)
            if close:
                await close()


def build_external_gateway() -> ExternalGateway:
    s = get_settings()

    def pick(code: str, real_cls, mock_cls, url: str):
        return real_cls(url) if s.mode_for(code) == "real" else mock_cls()

    return ExternalGateway(
        dms=pick("dms", HttpDmsClient, MockDmsClient, s.dms_base_url),
        cic=pick("cic", HttpCicClient, MockCicClient, s.cic_base_url),
        t24=pick("t24", HttpT24Client, MockT24Client, s.t24_base_url),
        los=pick("los", HttpLosClient, MockLosClient, s.los_base_url),
    )


@lru_cache
def get_external_gateway() -> ExternalGateway:
    return build_external_gateway()
