"""SEC-01/SEC-05: Settings từ chối khởi động ở ENV=prod nếu còn cấu hình mặc định của dev; SEC-09: thinking theo .env."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.modules.investigation.agent.loop import AgentLoop

GOOD = {
    "env": "prod",
    "jwt_secret": "x" * 48,
    "minio_access_key": "svc-minio-user",
    "minio_secret_key": "S3cr3t-minio-password-123",
    "database_url": "postgresql+asyncpg://credit:Str0ng-pass@postgres:5432/credit",
    "cors_origins": ["https://app.example.com"],
}


def make(**over) -> Settings:
    return Settings(_env_file=None, **{**GOOD, **over})


def test_prod_ok_with_hardened_values():
    assert make().env == "prod"


@pytest.mark.parametrize(
    "over",
    [
        {"jwt_secret": "change-me-in-prod"},
        {"jwt_secret": "short"},
        {"minio_access_key": "minioadmin"},
        {"minio_secret_key": "minioadmin"},
        {"database_url": "postgresql+asyncpg://credit:credit@postgres:5432/credit"},
        {"debug": True},
        {"cors_origins": []},
        {"cors_origins": ["*"]},
        {"cors_origins": ["http://localhost:5173"]},
        {"cors_origins": ["https://127.0.0.1"]},
        {"cors_origins": ["http://app.example.com"]},
    ],
)
def test_prod_rejects_unsafe_values(over):
    with pytest.raises(ValidationError):
        make(**over)


def test_prod_reports_all_errors_at_once():
    with pytest.raises(ValidationError) as ei:
        make(jwt_secret="change-me-in-prod", minio_access_key="minioadmin", cors_origins=["*"])
    msg = str(ei.value)
    assert "JWT_SECRET" in msg and "MINIO" in msg and "CORS_ORIGINS" in msg


@pytest.mark.parametrize("env", ["dev", "test"])
def test_non_prod_keeps_defaults(env):
    # dev/test không bị chặn dù dùng secret/CORS mặc định
    s = Settings(_env_file=None, env=env, jwt_secret="change-me-in-prod", minio_access_key="minioadmin")
    assert s.env == env


def test_cors_origins_csv_from_env(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://a.example.com, https://b.example.com")
    s = Settings(_env_file=None, **{k: v for k, v in GOOD.items() if k != "cors_origins"})
    assert s.cors_origins == ["https://a.example.com", "https://b.example.com"]


def test_agent_llm_kwargs_do_not_hardcode_thinking():
    """SEC-09: enable_thinking phải do settings.llm_enable_thinking quyết định, không bị hardcode."""

    class _State:
        trace_id = None
        parent_observation_id = None
        max_output_tokens = None
        llm_step_timeout_s = None
        llm_timings: list = []

    kwargs = AgentLoop._build_llm_kwargs(_State(), name="step")
    assert "enable_thinking" not in kwargs
