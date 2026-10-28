from functools import lru_cache

from app.core.config import settings
from app.infrastructure.external.cic.client import CicClient
from app.infrastructure.external.cic.mock_client import MockCicClient


@lru_cache
def get_cic_client() -> CicClient | MockCicClient:
    return MockCicClient() if settings.external_use_mock else CicClient()
