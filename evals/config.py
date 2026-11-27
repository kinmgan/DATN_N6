"""Configuration loader for the evaluation framework.

Reads from `evals/.env` (if present), falls back to `backend/.env`, and allows
override via standard environment variables.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parent.parent
EVALS_DIR = Path(__file__).resolve().parent
BACKEND_ENV = REPO_ROOT / "backend" / ".env"
EVALS_ENV = EVALS_DIR / ".env"


def _resolve_env_files() -> tuple[str, ...]:
    files: list[str] = []
    if BACKEND_ENV.exists():
        files.append(str(BACKEND_ENV))
    if EVALS_ENV.exists():
        files.append(str(EVALS_ENV))
    return tuple(files)


class EvalSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_resolve_env_files(),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Backend API (Stage 1 Runner) ---
    eval_api_base_url: str = Field(default="http://localhost:8000", alias="EVAL_API_BASE_URL")
    eval_username: str = Field(default="", alias="EVAL_USERNAME")
    eval_password: str = Field(default="", alias="EVAL_PASSWORD")
    eval_request_timeout_s: float = Field(default=180.0, alias="EVAL_REQUEST_TIMEOUT_S")

    # --- PostgreSQL (Stage 1 DB enrichment & Stage 2 Chunk Audit) ---
    database_url: str = Field(
        default="postgresql+asyncpg://credit:credit@localhost:5434/credit",
        alias="DATABASE_URL",
    )

    # --- MinIO (Stage 4 Layer 1 OCR lookup) ---
    minio_endpoint: str = Field(default="http://localhost:9000", alias="MINIO_ENDPOINT")
    minio_access_key: str = Field(default="minioadmin", alias="MINIO_ACCESS_KEY")
    minio_secret_key: str = Field(default="minioadmin", alias="MINIO_SECRET_KEY")
    minio_bucket: str = Field(default="credit-docs", alias="MINIO_BUCKET")

    # --- Langfuse REST API (Stage 1 Performance & Span telemetry) ---
    langfuse_enabled: bool = Field(default=False, alias="LANGFUSE_ENABLED")
    langfuse_host: str = Field(default="http://localhost:3000", alias="LANGFUSE_HOST")
    langfuse_public_key: str = Field(default="", alias="LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: str = Field(default="", alias="LANGFUSE_SECRET_KEY")

    # --- Agent model & pipeline metadata (for manifest pinning) ---
    llm_base_url: str = Field(default="https://openrouter.ai/api/v1", alias="LLM_BASE_URL")
    llm_model: str = Field(default="qwen/qwen3-32b", alias="LLM_MODEL")
    llm_temperature: float = Field(default=0.2, alias="LLM_TEMPERATURE")
    llm_top_p: float = Field(default=0.9, alias="LLM_TOP_P")
    llm_max_tokens: int = Field(default=2048, alias="LLM_MAX_TOKENS")
    llm_enable_thinking: bool | None = Field(default=None, alias="LLM_ENABLE_THINKING")
    embedding_model: str = Field(default="baai/bge-m3", alias="EMBEDDING_MODEL")
    agent_max_steps: int = Field(default=6, alias="AGENT_MAX_STEPS")
    agent_max_tool_calls: int = Field(default=7, alias="AGENT_MAX_TOOL_CALLS")
    enable_intent_gate: bool = Field(default=True, alias="ENABLE_INTENT_GATE")
    intent_confidence_threshold: float = Field(default=0.75, alias="INTENT_CONFIDENCE_THRESHOLD")
    chunk_overlap_chars: int = Field(default=150, alias="CHUNK_OVERLAP_CHARS")

    # --- LLM-as-Judge (OpenRouter / OpenAI-compatible) ---
    judge_base_url: str = Field(
        default="https://openrouter.ai/api/v1",
        alias="EVAL_JUDGE_BASE_URL",
    )
    judge_api_key: str = Field(default="", alias="EVAL_JUDGE_API_KEY")
    llm_api_key: str = Field(default="", alias="LLM_API_KEY")
    judge_primary_model: str = Field(
        default="anthropic/claude-sonnet-4.6",
        alias="EVAL_JUDGE_PRIMARY_MODEL",
    )
    judge_secondary_model: str = Field(
        default="google/gemini-2.5-pro",
        alias="EVAL_JUDGE_SECONDARY_MODEL",
    )
    # Independent third judge used only when primary and secondary disagree by > 0.5.
    # Must differ from both; empty -> no tiebreak (mean of the two scores).
    judge_tiebreaker_model: str = Field(
        default="openai/gpt-5.1",
        alias="EVAL_JUDGE_TIEBREAKER_MODEL",
    )
    judge_max_tokens: int = Field(default=4000, alias="EVAL_JUDGE_MAX_TOKENS")
    judge_timeout_s: float = Field(default=180.0, alias="EVAL_JUDGE_TIMEOUT_S")
    judge_concurrency: int = Field(default=4, alias="EVAL_JUDGE_CONCURRENCY")

    # --- Chunking parameters (matches backend chunker.py) ---
    chunk_max_chars: int = Field(default=1200, alias="EVAL_CHUNK_MAX_CHARS")
    chunk_max_chars_tolerance: int = Field(default=200, alias="EVAL_CHUNK_MAX_CHARS_TOLERANCE")

    # --- Paths ---
    golden_path: Path = Field(default=EVALS_DIR / "golden" / "golden_set.json")
    runs_dir: Path = Field(default=EVALS_DIR / "runs")
    cache_dir: Path = Field(default=EVALS_DIR / "cache")
    reports_dir: Path = Field(default=EVALS_DIR / "reports")

    @property
    def effective_judge_api_key(self) -> str:
        return self.judge_api_key or self.llm_api_key or os.getenv("OPENROUTER_API_KEY", "")

    @property
    def asyncpg_dsn(self) -> str:
        """Convert SQLAlchemy asyncpg URL to plain asyncpg DSN."""
        url = self.database_url
        if url.startswith("postgresql+asyncpg://"):
            return "postgresql://" + url[len("postgresql+asyncpg://") :]
        return url

    def model_summary(self) -> dict[str, Any]:
        return {
            "api_base_url": self.eval_api_base_url,
            "agent_model": self.llm_model,
            "judge_primary_model": self.judge_primary_model,
            "judge_secondary_model": self.judge_secondary_model,
            "langfuse_enabled": self.langfuse_enabled,
        }

    def experiment_snapshot(self) -> dict[str, Any]:
        """Full model, agent, retrieval, and judge configuration snapshot for run comparison."""
        return {
            "model_config": {
                "llm_model": self.llm_model,
                "llm_base_url": self.llm_base_url,
                "llm_temperature": self.llm_temperature,
                "llm_top_p": self.llm_top_p,
                "llm_max_tokens": self.llm_max_tokens,
                "llm_enable_thinking": self.llm_enable_thinking,
            },
            "agent_config": {
                "agent_max_steps": self.agent_max_steps,
                "agent_max_tool_calls": self.agent_max_tool_calls,
                "enable_intent_gate": self.enable_intent_gate,
                "intent_confidence_threshold": self.intent_confidence_threshold,
            },
            "retrieval_config": {
                "embedding_model": self.embedding_model,
                "chunk_max_chars": self.chunk_max_chars,
                "chunk_overlap_chars": self.chunk_overlap_chars,
            },
            "judge_config": {
                "judge_primary_model": self.judge_primary_model,
                "judge_secondary_model": self.judge_secondary_model,
                "judge_tiebreaker_model": self.judge_tiebreaker_model,
            },
        }


def get_eval_settings() -> EvalSettings:
    return EvalSettings()
