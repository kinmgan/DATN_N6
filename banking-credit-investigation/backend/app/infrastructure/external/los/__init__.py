from functools import lru_cache

from app.core.config import settings
from app.infrastructure.external.los.client import LosClient
from app.infrastructure.external.los.mock_client import MockLosClient


@lru_cache
def get_los_client() -> LosClient | MockLosClient:
    return MockLosClient() if settings.external_use_mock else LosClient()
