from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCKED_PRIMARY_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
PREVIOUS_NVIDIA_MODEL = "nvidia/nemotron-3-ultra-550b-a55b"  # Kept for rollback reference only
DEFAULT_NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
DEFAULT_JINA_BASE_URL = "https://api.jina.ai/v1"
DEFAULT_JINA_EMBEDDING_MODEL = "jina-embeddings-v5-text-small"
DEFAULT_JINA_EMBEDDING_DIM = 1024
DEFAULT_JINA_RERANKER_MODEL = "jina-reranker-v3.5"
# Legacy Mistral defaults retained only for backward-compatible unmounted modules
DEFAULT_MISTRAL_OCR_MODEL = "mistral-ocr-4-1"
DEFAULT_MISTRAL_EMBEDDING_MODEL = "mistral-embed"
DEFAULT_MISTRAL_EMBEDDING_DIM = 1024
DEFAULT_MISTRAL_CHAT_MODEL = "mistral-small-latest"
DEFAULT_GROQ_MODEL = "qwen/qwen3.8-27b"
DEFAULT_TTS_MODEL = "mithi-v1-edge"
DEFAULT_TTS_VOICE = "charvi"
DEFAULT_STT_MODEL = "whisper-small"


def _default_model_cache_dir() -> str:
    win_path = Path(r"D:\EduMentorAI\models")
    if win_path.parent.exists():
        return str(win_path)
    return "/app/models"

BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent


class HealthStatus(str, Enum):
    READY = "READY"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    ERROR = "ERROR"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # APPLICATION
    APP_NAME: str = "EduMentorAI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    FRONTEND_URL: str = "http://localhost:3000"

    # DATABASE (Neon Lakebase Postgres: pooled for app, unpooled/direct for Alembic)
    DATABASE_URL: str | None = None
    DATABASE_URL_UNPOOLED: str | None = None

    # AUTH
    JWT_SECRET: str | None = None
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    RESET_TOKEN_EXPIRE_MINUTES: int = 60
    ADMIN_EMAILS: str = ""  # Comma-separated emails authorized for internal admin endpoints

    # AI PROVIDERS — PHASE 2 (locked primary brain: Nemotron 3.5 Super VL 120B A12B)
    NVIDIA_API_KEY: str | None = None
    NVIDIA_BASE_URL: str = DEFAULT_NVIDIA_BASE_URL
    NVIDIA_MODEL: str = LOCKED_PRIMARY_MODEL
    NVIDIA_API_MODEL: str = LOCKED_PRIMARY_MODEL  # Backward-compatible alias

    # JINA AI (Active Embeddings & Reranking — CC-BY-NC-4.0 weights; paid API for commercial use)
    JINA_API_KEY: str | None = None
    JINA_BASE_URL: str = DEFAULT_JINA_BASE_URL
    JINA_EMBEDDING_MODEL: str = DEFAULT_JINA_EMBEDDING_MODEL
    JINA_EMBEDDING_DIM: int = DEFAULT_JINA_EMBEDDING_DIM
    JINA_RERANKER_MODEL: str = DEFAULT_JINA_RERANKER_MODEL
    JINA_RERANKER_ENABLED: bool = True
    JINA_RERANKER_CANDIDATE_LIMIT: int = 12

    # LEGACY MISTRAL FIELDS (unused by active runtime; retained for legacy compatibility)
    MISTRAL_API_KEY: str | None = None
    MISTRAL_CHAT_API_KEY: str | None = None
    MISTRAL_BASE_URL: str = "https://api.mistral.ai/v1"
    MISTRAL_OCR_MODEL: str = DEFAULT_MISTRAL_OCR_MODEL
    MISTRAL_EMBEDDING_MODEL: str = DEFAULT_MISTRAL_EMBEDDING_MODEL
    MISTRAL_EMBEDDING_DIM: int = DEFAULT_MISTRAL_EMBEDDING_DIM
    MISTRAL_CHAT_MODEL: str = DEFAULT_MISTRAL_CHAT_MODEL
    MISTRAL_OCR_ENABLED: bool = False  # Safe default: never trigger paid OCR implicitly

    GROQ_API_KEY: str | None = None
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GROQ_MODEL: str = DEFAULT_GROQ_MODEL

    # LOCAL TTS (Mithi v1 Edge — self-hosted Apache-2.0, zero external APIs)
    TTS_PROVIDER: str = "local"
    TTS_MODEL: str = DEFAULT_TTS_MODEL
    TTS_DEVICE: str = "cpu"
    TTS_THREADS: int = 4
    TTS_DEFAULT_VOICE: str = DEFAULT_TTS_VOICE
    TTS_MAX_SEGMENT_CHARS: int = 400

    # LOCAL STT (Whisper Small INT8 via faster-whisper — zero external APIs)
    STT_PROVIDER: str = "local"
    STT_MODEL: str = DEFAULT_STT_MODEL
    STT_DEVICE: str = "cpu"
    STT_COMPUTE_TYPE: str = "int8"
    STT_MAX_AUDIO_SECONDS: int = 120
    STT_MAX_UPLOAD_MB: int = 15

    # PERSISTENT LOCAL MODEL CACHE (host D:\EduMentorAI\models or container /app/models)
    MODEL_CACHE_DIR: str = _default_model_cache_dir()

    # LOCAL OCR PROVIDER
    OCR_PROVIDER: str = "local"
    OCR_ENGINE: str = "tesseract"

    # VIDEO & LOCAL AVATAR (Phase 3 — lightweight 2D renderer + FFmpeg)
    VIDEO_WIDTH: int = 1280
    VIDEO_HEIGHT: int = 720
    VIDEO_FPS: int = 8
    VIDEO_MAX_SEGMENT_SECONDS: int = 600  # Hard 10-minute max per video part
    AVATAR_DEFAULT_ID: str = "ananya_2d"

    # AI RELIABILITY, RAG & COST PROTECTION
    AI_REQUEST_TIMEOUT_SECONDS: float = 90.0
    AI_MAX_RETRIES: int = 2
    RAG_CHUNK_SIZE_TOKENS: int = 450
    RAG_CHUNK_OVERLAP_TOKENS: int = 75
    RAG_TOP_K: int = 6
    RAG_SIMILARITY_THRESHOLD: float = 0.25
    AI_MAX_DAILY_REQUESTS: int = 200
    AI_MAX_OCR_PAGES_PER_DOC: int = 50
    AI_MAX_ESTIMATED_DAILY_COST_USD: float = 2.00

    # STORAGE (Centralized local storage on D: drive; future cloud adapters plug in here)
    STORAGE_BACKEND: str = "local"
    LOCAL_STORAGE_ROOT: str = r"D:\EduMentorAI"
    MAX_UPLOAD_SIZE_MB: int = 50

    # FUTURE CLOUD STORAGE (not used when STORAGE_BACKEND=local)
    R2_ACCOUNT_ID: str | None = None
    R2_ACCESS_KEY_ID: str | None = None
    R2_SECRET_ACCESS_KEY: str | None = None
    R2_BUCKET_NAME: str | None = None
    R2_ENDPOINT: str | None = None

    # LOCAL AI / OCR / VIDEO
    LOCAL_AI_ENABLED: bool = False
    LOCAL_GPU_ENABLED: bool = False
    LOCAL_OCR_ENABLED: bool = True
    TESSERACT_CMD: str | None = None
    TESSDATA_DIR: str | None = None
    OCR_LANGUAGES: str = "eng+hin"
    OCR_MAX_PAGES: int = 30
    OCR_PAGE_TIMEOUT_SECONDS: int = 30
    OCR_MIN_CONFIDENCE: float = 40.0
    OCR_RENDER_DPI: int = 220
    AVATAR_DEVICE: str = "cpu"
    FFMPEG_PATH: str = "ffmpeg"

    # LANGUAGE
    DEFAULT_LANGUAGE: str = "en"
    SUPPORTED_LANGUAGES: str = "en,hi,hinglish,mr"

    # EMAIL / SMTP (optional; password reset delivery when configured)
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM: str | None = None
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False

    # RATE LIMITING (optional shared Redis URL for multi-worker deployments)
    REDIS_URL: str | None = None

    # COOKIE AUTH SETTINGS
    AUTH_COOKIE_SECURE: bool | None = None  # Defaults to True outside development

    @field_validator("NVIDIA_MODEL", "NVIDIA_API_MODEL", mode="before")
    @classmethod
    def enforce_nemotron_model(cls, v: str | None) -> str:
        if not v or not str(v).strip():
            return LOCKED_PRIMARY_MODEL
        return str(v).strip()

    @field_validator(
        "DATABASE_URL",
        "DATABASE_URL_UNPOOLED",
        "JWT_SECRET",
        "NVIDIA_API_KEY",
        "JINA_API_KEY",
        "MISTRAL_API_KEY",
        "MISTRAL_CHAT_API_KEY",
        "GROQ_API_KEY",
        "R2_ACCOUNT_ID",
        "R2_ACCESS_KEY_ID",
        "R2_SECRET_ACCESS_KEY",
        "R2_BUCKET_NAME",
        "R2_ENDPOINT",
        "SMTP_HOST",
        "SMTP_USER",
        "SMTP_PASSWORD",
        "SMTP_FROM",
        "REDIS_URL",
        mode="before",
    )
    @classmethod
    def empty_str_to_none(cls, v: Any) -> Any:
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @property
    def is_development(self) -> bool:
        return self.APP_ENV.lower() in {"development", "dev", "local", "test"}

    @property
    def supported_languages_list(self) -> list[str]:
        return [lang.strip() for lang in self.SUPPORTED_LANGUAGES.split(",") if lang.strip()]

    def get_database_status(self) -> HealthStatus:
        if not self.DATABASE_URL:
            return HealthStatus.NOT_CONFIGURED
        if not (
            self.DATABASE_URL.startswith("postgres://")
            or self.DATABASE_URL.startswith("postgresql")
            or self.DATABASE_URL.startswith("sqlite")
        ):
            return HealthStatus.ERROR
        return HealthStatus.READY

    def get_auth_status(self) -> HealthStatus:
        if not self.JWT_SECRET:
            return HealthStatus.NOT_CONFIGURED
        if len(self.JWT_SECRET) < 32:
            return HealthStatus.ERROR
        return HealthStatus.READY

    def get_r2_status(self) -> HealthStatus:
        fields = [
            self.R2_ACCOUNT_ID,
            self.R2_ACCESS_KEY_ID,
            self.R2_SECRET_ACCESS_KEY,
            self.R2_BUCKET_NAME,
        ]
        if not any(fields):
            return HealthStatus.NOT_CONFIGURED
        if not all(fields):
            return HealthStatus.ERROR
        return HealthStatus.READY

    def get_service_status(self, service: str) -> HealthStatus:
        """Check configuration status of a service without exposing secrets."""
        checks = {
            "database": self.get_database_status(),
            "auth": self.get_auth_status(),
            "r2": self.get_r2_status(),
            "nvidia": HealthStatus.READY if self.NVIDIA_API_KEY else HealthStatus.NOT_CONFIGURED,
            "jina": HealthStatus.READY if self.JINA_API_KEY else HealthStatus.NOT_CONFIGURED,
            "groq": HealthStatus.READY if self.GROQ_API_KEY else HealthStatus.NOT_CONFIGURED,
            "tts_local": HealthStatus.READY
            if (Path(self.MODEL_CACHE_DIR) / "tts" / "mithi-v1-edge" / "run.py").is_file()
            else HealthStatus.NOT_CONFIGURED,
            "stt_local": HealthStatus.READY
            if (Path(self.MODEL_CACHE_DIR) / "stt" / "whisper-small" / "model.bin").is_file()
            else HealthStatus.NOT_CONFIGURED,
            "email": HealthStatus.READY
            if (self.SMTP_HOST and self.SMTP_FROM)
            else HealthStatus.NOT_CONFIGURED,
        }
        return checks.get(service, HealthStatus.ERROR)

    def get_overall_health(self) -> dict[str, Any]:
        """Get configuration health status for all services (no secrets included)."""
        services = [
            "database",
            "auth",
            "r2",
            "nvidia",
            "jina",
            "groq",
            "tts_local",
            "stt_local",
            "email",
        ]
        statuses = {s: self.get_service_status(s).value for s in services}

        required_services = ["database", "auth"]
        if any(statuses[svc] == HealthStatus.ERROR.value for svc in required_services):
            overall = HealthStatus.ERROR
        elif any(statuses[svc] != HealthStatus.READY.value for svc in required_services):
            overall = HealthStatus.NOT_CONFIGURED
        else:
            overall = HealthStatus.READY

        return {
            "status": overall.value,
            "phase": 5,
            "environment": self.APP_ENV,
            "storage_backend": self.STORAGE_BACKEND,
            "primary_model_locked": self.NVIDIA_MODEL,
            "embedding_model": self.JINA_EMBEDDING_MODEL,
            "embedding_dim": self.JINA_EMBEDDING_DIM,
            "reranker_model": self.JINA_RERANKER_MODEL,
            "ocr_provider": self.OCR_PROVIDER,
            "ocr_engine": self.OCR_ENGINE,
            "ocr_available": self.LOCAL_OCR_ENABLED,
            "tts_provider": self.TTS_PROVIDER,
            "tts_model": self.TTS_MODEL,
            "stt_provider": self.STT_PROVIDER,
            "stt_model": self.STT_MODEL,
            "stt_compute_type": self.STT_COMPUTE_TYPE,
            "services": statuses,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
