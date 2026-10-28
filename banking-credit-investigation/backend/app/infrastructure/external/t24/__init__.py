from functools import lru_cache

from app.core.config import settings
from app.infrastructure.external.t24.client import T24Client
from app.infrastructure.external.t24.mock_client import MockT24Client


@lru_cache
def get_t24_client() -> T24Client | MockT24Client:
    return MockT24Client() if settings.external_use_mock else T24Client()
