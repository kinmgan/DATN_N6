"""Cấu hình toàn hệ thống (Pydantic BaseSettings).

Mọi giá trị đọc từ biến môi trường / file `.env` (xem `.env.example`).
Dùng `get_settings()` ở mọi nơi để có một instance duy nhất (cache).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ExternalMode = Literal["mock", "real"]

_WEAK_JWT_SECRETS = {"", "change-me-in-prod", "change-me", "secret"}
_MIN_JWT_SECRET_LEN = 32


_BACKEND_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(_BACKEND_ENV, ".env"), env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    # ---- Ứng dụng ------------------------------------------------------
    app_name: str = "banking-credit-investigation"
    env: Literal["dev", "test", "prod"] = "dev"
    debug: bool = False
    log_level: str = "INFO"
    log_json: bool = False  # True: log dạng JSON (nên bật ở prod)
    api_prefix: str = "/api/v1"
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
            "http://localhost",
            "http://127.0.0.1",
        ]
    )

    # ---- Bảo mật (JWT & PII Redaction) ---------------------------------
    jwt_secret: str = "change-me-in-prod"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    # SEC-02: khoá tạm khi đăng nhập sai nhiều lần (đếm trên Redis)
    login_throttle_enabled: bool = True
    login_max_failures: int = 5  # theo (username, IP)
    login_ip_max_failures: int = 20  # theo IP, mọi username
    login_window_seconds: int = 900
    login_lockout_seconds: int = 900
    pii_redaction_enabled: bool = True  # Che giấu PII/secrets trong logs và Langfuse traces

    # ---- SSO Microsoft (Entra ID) -------------------------------------
    # Đăng nhập bằng id_token Microsoft; vẫn cấp JWT nội bộ nên phân quyền/logout giữ nguyên.
    # Không tự tạo tài khoản: chỉ user admin đã tạo sẵn (khớp email lần đầu, sau đó khớp tid+oid).
    sso_microsoft_enabled: bool = False
    ms_client_id: str = ""  # Application (client) ID của app đăng ký trên Entra; token phải có aud = giá trị này
    # `tid` được phép, cách nhau dấu phẩy. Tài khoản Microsoft cá nhân dùng tid cố định
    # 9188040d-6c67-4c5b-b112-36a304b66dad; tổ chức thì dùng Tenant ID của tổ chức đó.
    ms_allowed_tenant_ids: Annotated[list[str], NoDecode] = Field(default_factory=list)
    ms_authority_host: str = "https://login.microsoftonline.com"
    ms_jwks_cache_seconds: int = 86400

    # ---- PostgreSQL (quan hệ + pgvector) -------------------------------
    database_url: str = "postgresql+asyncpg://credit:credit@localhost:5434/credit"
    db_pool_size: int = 10
    db_max_overflow: int = 10
    db_echo: bool = False

    # ---- Redis (ARQ queue) --------------------------------------------
    redis_url: str = "redis://localhost:6379/0"

    # ---- MinIO / S3 ----------------------------------------------------
    minio_endpoint: str = "http://localhost:9000"
    # Endpoint mà TRÌNH DUYỆT truy cập được (dùng ký presigned URL). Trong docker
    # `minio_endpoint` là http://minio:9000 nên cần tách riêng.
    minio_public_endpoint: str | None = None
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_bucket: str = "credit-docs"
    minio_region: str = "us-east-1"
    presigned_url_expire_seconds: int = 900

    # ---- LLM (OpenAI-compatible: OpenRouter, OpenAI, hoặc Remote GPU Server)
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_api_key: str = "EMPTY"
    llm_model: str = "qwen/qwen3-32b"
    llm_timeout_seconds: float = 120.0
    llm_temperature: float = 0.2
    llm_top_p: float = 0.9
    llm_max_tokens: int = 4096  # 2048 cắt ngang câu trả lời đánh giá dài; các run eval báo cáo dùng 4096
    # Context window của mô hình (khớp --max-model-len của vLLM; Qwen3-14B gốc là 32768). 0 = không chặn
    llm_context_window: int = 65536
    llm_enable_thinking: bool | None = None  # Qwen3/vLLM: chỉ gửi chat_template_kwargs khi khác None
    # Đo TTFT / first text / last text: `chat()` chạy ở chế độ stream rồi gom lại (kết quả giữ nguyên).
    # Tắt nếu nhà cung cấp không stream được kèm tools -> về đường gọi không stream, chỉ còn tổng thời gian.
    llm_timing_enabled: bool = True
    # Cho phép model phát nhiều tool_call trong 1 lượt (agent chạy song song các tool độc lập).
    # Chỉ gửi kèm `tools`; tự bỏ qua với Google AI Studio endpoint.
    llm_parallel_tool_calls: bool = True

    # ---- Embedding (OpenAI-compatible; đầu ra PHẢI 1024 chiều khớp vector(1024))
    embedding_base_url: str = "https://openrouter.ai/api/v1"
    embedding_api_key: str = "EMPTY"
    embedding_model: str = "baai/bge-m3"
    embedding_dim: int = 1024  # PHẢI khớp document_chunks.embedding = vector(1024)
    embedding_batch_size: int = 32

    # ---- Langfuse ------------------------------------------------------
    langfuse_enabled: bool = False
    langfuse_host: str = "http://localhost:3000"
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    # Địa chỉ Langfuse mà TRÌNH DUYỆT của admin truy cập được (langfuse_host có thể là địa chỉ nội bộ).
    # Rỗng = không hiện link "Mở Langfuse" ở trang Hiệu năng AI.
    langfuse_public_url: str = ""

    # ---- Nguồn ngoài (DMS / CIC / T24 / LOS) ---------------------------
    external_mode: ExternalMode = "mock"  # mặc định cho cả 4 hệ thống
    external_mode_dms: ExternalMode | None = None
    external_mode_cic: ExternalMode | None = None
    external_mode_t24: ExternalMode | None = None
    external_mode_los: ExternalMode | None = None
    dms_base_url: str = "http://dms.internal"
    cic_base_url: str = "http://cic.internal"
    t24_base_url: str = "http://t24.internal"
    los_base_url: str = "http://los.internal"
    external_api_key: str = ""
    external_timeout_seconds: float = 10.0
    external_max_retries: int = 2
    external_retry_backoff_seconds: float = 0.5
    breaker_failure_threshold: int = 5
    breaker_reset_seconds: float = 30.0
    # AI-04: hạn mức số lần gọi LIVE mỗi (workspace, hệ thống) trong ngày (giờ VN). 0 = không giới hạn.
    # Đọc cache không tính. Lần lỗi/timeout đã gửi đi vẫn tính (đã tiêu tài nguyên / có thể bị tính phí).
    external_daily_quota_cic: int = 5
    external_daily_quota_t24: int = 20
    external_max_concurrency: int = 4  # số request đồng thời tối đa tới 1 nguồn (mỗi process)
    # AI-09: hệ thống có được TỰ gọi CIC khi chưa có snapshot (agent + kéo sẵn khi đồng bộ hồ sơ)? Để trống = có ở dev/test/eval, KHÔNG ở prod
    # (chuyên viên phải xác nhận; CIC thật có phí và cần mục đích + sự đồng ý của khách hàng).
    agent_cic_auto_fetch: bool | None = None
    seed_dir: Path = Field(
        default_factory=lambda: (
            Path("seed")
            if Path("seed").is_dir()
            else (Path("../seed") if Path("../seed").is_dir() else Path("/seed"))
        )
    )

    # ---- DMS trên Cloudflare R2 (Private Bucket, chỉ đọc) --------------
    dms_r2_endpoint: str = ""  # VD: https://<account_id>.r2.cloudflarestorage.com
    dms_r2_access_key_id: str = ""
    dms_r2_secret_access_key: str = ""
    dms_r2_bucket: str = "dms-docs"
    dms_r2_region: str = "auto"

    # ---- Giới hạn Agent (NFR-001: dừng an toàn) ------------------------
    agent_max_steps: int = 6  # Tối đa 6 vòng suy luận LLM
    # Ngân sách tối đa 12 lần gọi tool trong 1 Run (gọi song song nhiều tool/bước nên cần dư hơn số bước)
    agent_max_tool_calls: int = 12
    # `calculate` (Python thuần, kết quả ngắn) không tính vào `agent_max_tool_calls`; trần riêng chống lặp vô hạn
    agent_max_calculate_calls: int = 30
    # Bước lập kế hoạch sau khi đọc cẩm nang (agent/planner.py). Tắt mặc định: với model 14B–32B, kế hoạch lập từ
    # cẩm nang bắt tính lại toàn bộ từ số liệu gốc, tốn bước và sai nhiều hơn (implementation-report mục 14-15)
    agent_planning_enabled: bool = False
    # Bật suy luận (thinking) ở N bước đầu của agent, lúc chọn nguồn cần tra; các bước sau theo `llm_enable_thinking`.
    # 0 = không can thiệp bước nào
    agent_thinking_steps: int = 0
    agent_timeout_seconds: float = 120.0
    # Phần context chừa thêm (ngoài llm_max_tokens) vì số token chỉ là ước lượng
    agent_context_reserve_tokens: int = 2048
    # Trần cho MỘT lần gọi LLM trong loop (gồm cả retry của SDK); `agent_timeout_seconds` chỉ xét giữa các bước
    agent_llm_step_timeout_seconds: float = 90.0
    # Trần token đầu ra cho lần gọi chắc chắn là kết luận (ép tổng hợp, sửa JSON); tự hạ nếu context không đủ chỗ
    agent_final_max_tokens: int = 6144
    # AI-03: checkpoint trạng thái agent trên Redis để chạy tiếp; 0 = tắt
    agent_checkpoint_ttl_seconds: int = 3600

    # ---- Intent Gate (Call 1 - Gatekeeper) -----------------------------
    enable_intent_gate: bool = True
    intent_confidence_threshold: float = 0.75
    intent_history_max_turns: int = 6

    # ---- Xử lý tài liệu ------------------------------------------------
    chunk_max_chars: int = 1200
    chunk_overlap_chars: int = 150
    # ---- OCR (ảnh / PDF scan) - dùng chung cho kho tri thức và hồ sơ doanh nghiệp
    ocr_engine: Literal["rapid_vietocr", "none"] = "rapid_vietocr"  # "none": chỉ đọc text layer
    ocr_lang: str = "vi"  # mã ngôn ngữ OCR (vi, en, ch...)
    ocr_device: str = "cpu"  # "cpu" | "gpu:0"
    ocr_vietocr_model: str = "vgg_seq2seq"  # "vgg_seq2seq" (nhanh, chuẩn TV) | "vgg_transformer"
    ocr_remove_red_stamp: bool = True  # lọc con dấu đỏ theo kênh HSV trước khi OCR
    ocr_render_dpi: int = 200  # DPI khi dựng ảnh trang PDF để OCR (200 DPI tối ưu tốc độ/chất lượng)
    ocr_max_image_side: int = 4000  # giới hạn cạnh ảnh (px) đủ cho trang A4
    ocr_min_confidence: float = 0.50  # bỏ dòng OCR có độ tin cậy thấp hơn
    ocr_review_confidence_threshold: float = 0.80  # trang OCR điểm thấp hơn -> "Cần kiểm tra"
    ocr_review_dropped_ratio: float = 0.10  # tỉ lệ dòng bị bỏ cao hơn -> "Cần kiểm tra"
    ocr_min_text_chars_per_page: int = 50  # trang PDF ít chữ hơn ngưỡng -> coi là scan, chạy OCR
    ocr_max_pages: int = 300
    ocr_detect_tables: bool = True

    # ---- Worker (ARQ) --------------------------------------------------
    worker_max_jobs: int = 1  # xử lý tuần tự từng tài liệu trên CPU để tránh tranh chấp RAM khi render/OCR
    worker_job_timeout_seconds: int = 1800
    worker_enable_sync_cron: bool = False  # bật polling LOS/DMS

    # ---- Trang thẩm định -----------------------------------------------
    appraisal_max_steps: int = 12  # ngân sách riêng của lượt sinh section trang thẩm định
    appraisal_max_tool_calls: int = 16
    appraisal_timeout_seconds: float = 360.0
    appraisal_max_tokens: int = 8192  # 20-40 ô kèm trích dẫn vượt xa llm_max_tokens của chat
    appraisal_llm_step_timeout_seconds: float = 240.0  # sinh vài nghìn token vượt trần 90 giây của chat
    appraisal_turn_stale_minutes: int = 15  # turn PROCESSING quá hạn coi là treo

    @field_validator("cors_origins", "ms_allowed_tenant_ids", mode="before")
    @classmethod
    def _split_csv(cls, v):  # cho phép CORS_ORIGINS="a,b"
        if isinstance(v, str) and not v.strip().startswith("["):
            return [s.strip() for s in v.split(",") if s.strip()]
        return v

    @property
    def cic_auto_fetch_enabled(self) -> bool:
        return self.env != "prod" if self.agent_cic_auto_fetch is None else self.agent_cic_auto_fetch

    @model_validator(mode="after")
    def _guard_prod(self) -> Settings:
        """SEC-01/SEC-05: ở môi trường prod, từ chối khởi động nếu còn cấu hình mặc định của dev."""
        if self.env != "prod":
            return self
        errors: list[str] = []
        if self.jwt_secret in _WEAK_JWT_SECRETS or len(self.jwt_secret) < _MIN_JWT_SECRET_LEN:
            errors.append(f"JWT_SECRET còn mặc định hoặc ngắn hơn {_MIN_JWT_SECRET_LEN} ký tự")
        if self.minio_access_key == "minioadmin" or self.minio_secret_key == "minioadmin":
            errors.append("MINIO_ACCESS_KEY/MINIO_SECRET_KEY còn giá trị mặc định 'minioadmin'")
        if "credit:credit@" in self.database_url:
            errors.append("DATABASE_URL còn mật khẩu mặc định 'credit'")
        if self.debug:
            errors.append("DEBUG phải là false")
        if self.sso_microsoft_enabled and (not self.ms_client_id or not self.ms_allowed_tenant_ids):
            errors.append("SSO_MICROSOFT_ENABLED=true cần MS_CLIENT_ID và MS_ALLOWED_TENANT_IDS")
        if not self.cors_origins:
            errors.append("CORS_ORIGINS đang rỗng")
        for origin in self.cors_origins:
            o = origin.strip().lower()
            if o == "*" or "localhost" in o or "127.0.0.1" in o:
                errors.append(f"CORS_ORIGINS chứa origin không hợp lệ cho prod: {origin!r}")
            elif not o.startswith("https://"):
                errors.append(f"CORS_ORIGINS phải dùng https://: {origin!r}")
        if errors:
            raise ValueError("Cấu hình ENV=prod không an toàn:\n - " + "\n - ".join(errors))
        return self

    @field_validator("seed_dir", mode="after")
    @classmethod
    def _resolve_seed_dir(cls, v: Path) -> Path:
        if v.is_dir():
            return v
        backend_dir = _BACKEND_ENV.parent
        candidate = (backend_dir / v).resolve()
        if candidate.is_dir():
            return candidate
        repo_seed = backend_dir.parent / "seed"
        if repo_seed.is_dir():
            return repo_seed
        return v

    def mode_for(self, system_code: str) -> ExternalMode:
        """Chế độ mock/real cho từng hệ thống (ưu tiên cấu hình riêng)."""
        return getattr(self, f"external_mode_{system_code.lower()}", None) or self.external_mode


@lru_cache
def get_settings() -> Settings:
    return Settings()
