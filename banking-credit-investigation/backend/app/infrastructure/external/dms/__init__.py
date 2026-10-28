from functools import lru_cache

from app.core.config import settings
from app.infrastructure.external.dms.client import DmsClient
from app.infrastructure.external.dms.mock_client import MockDmsClient


@lru_cache
def get_dms_client() -> DmsClient | MockDmsClient:
    return MockDmsClient() if settings.external_use_mock else DmsClient()
