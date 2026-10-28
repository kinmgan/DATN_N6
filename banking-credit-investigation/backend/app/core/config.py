"""Cấu hình ứng dụng, nạp từ biến môi trường / file .env."""
from functools import lru_cache

from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # App
    app_env: str = "dev"
    app_name: str = "banking-credit-investigation"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173"

    # PostgreSQL
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "credit_investigation"
    postgres_user: str = "postgres"
    postgres_password: str = "postgres"

    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0

    # MinIO
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_secure: bool = False
    minio_bucket_documents: str = "documents"
    minio_bucket_ocr: str = "ocr-results"

    # Security
    jwt_secret_key: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_hours: int = 8

    # LLM
    llm_base_url: str = "http://localhost:8001/v1"
    llm_api_key: str = "EMPTY"
    llm_model: str = "Qwen/Qwen2.5-14B-Instruct"
    llm_timeout_seconds: int = 90

    # Embedding
    embedding_base_url: str = "http://localhost:8002/v1"
    embedding_api_key: str = "EMPTY"
    embedding_model: str = "BAAI/bge-m3"
    embedding_dim: int = 1024

    # Agent
    agent_max_steps: int = 10
    agent_run_timeout_seconds: int = 90

    # Langfuse
    langfuse_enabled: bool = True
    langfuse_host: str = "http://localhost:3001"
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""

    # External gateways
    external_use_mock: bool = True
    external_timeout_seconds: float = 15
    external_max_retries: int = 2
    external_cb_failure_threshold: int = 5
    external_cb_recovery_seconds: int = 30
    dms_base_url: str = ""
    dms_api_key: str = ""
    cic_base_url: str = ""
    cic_api_key: str = ""
    t24_base_url: str = ""
    t24_api_key: str = ""
    los_base_url: str = ""
    los_api_key: str = ""

    @computed_field  # type: ignore[prop-decorator]
    @property
    def database_url(self) -> str:
        """URL async (asyncpg) dùng cho ứng dụng."""
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def database_url_sync(self) -> str:
        """URL sync (psycopg) dùng cho alembic."""
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
