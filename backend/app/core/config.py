from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCKED_PRIMARY_MODEL = "nvidia/nemotron-3-ultra-550b-a55b"
DEFAULT_NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
DEFAULT_MISTRAL_OCR_MODEL = "mistral-ocr-4-1"
DEFAULT_MISTRAL_EMBEDDING_MODEL = "mistral-embed"
DEFAULT_MISTRAL_EMBEDDING_DIM = 1024
DEFAULT_MISTRAL_CHAT_MODEL = "mistral-small-latest"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
DEFAULT_GEMINI_TTS_MODEL = "gemini-3.8-flash-tts"
DEFAULT_GEMINI_TTS_FALLBACK_MODEL = "gemini-3.8-flash-lite-tts"
DEFAULT_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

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

    # AI PROVIDERS — PHASE 2 (locked primary brain: Nemotron 3 Ultra 550B A55B)
    NVIDIA_API_KEY: str | None = None
    NVIDIA_BASE_URL: str = DEFAULT_NVIDIA_BASE_URL
    NVIDIA_MODEL: str = LOCKED_PRIMARY_MODEL
    NVIDIA_API_MODEL: str = LOCKED_PRIMARY_MODEL  # Backward-compatible alias

    MISTRAL_API_KEY: str | None = None
    MISTRAL_BASE_URL: str = "https://api.mistral.ai/v1"
    MISTRAL_OCR_MODEL: str = DEFAULT_MISTRAL_OCR_MODEL
    MISTRAL_EMBEDDING_MODEL: str = DEFAULT_MISTRAL_EMBEDDING_MODEL
    MISTRAL_EMBEDDING_DIM: int = DEFAULT_MISTRAL_EMBEDDING_DIM
    MISTRAL_CHAT_MODEL: str = DEFAULT_MISTRAL_CHAT_MODEL
    MISTRAL_OCR_ENABLED: bool = False  # Safe default: never trigger paid OCR implicitly

    GROQ_API_KEY: str | None = None
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GROQ_MODEL: str = DEFAULT_GROQ_MODEL

    # GEMINI TTS (Phase 3 — strict Free Tier protection)
    GEMINI_API_KEY: str | None = None
    GEMINI_BASE_URL: str = DEFAULT_GEMINI_BASE_URL
    GEMINI_MODEL: str = "gemini-1.5-pro"
    GEMINI_TTS_MODEL: str = DEFAULT_GEMINI_TTS_MODEL
    GEMINI_TTS_FALLBACK_MODEL: str = DEFAULT_GEMINI_TTS_FALLBACK_MODEL
    GEMINI_TTS_ENABLED: bool = True
    GEMINI_TTS_FREE_TIER_ONLY: bool = True
    GEMINI_TTS_FREE_TIER_CONFIRMED: bool = False  # Owner must confirm AI Studio billing tier
    GEMINI_TTS_AUTO_PAID_FALLBACK: bool = False
    GEMINI_TTS_MAX_RPM: int = 5
    GEMINI_TTS_MAX_RPD: int = 50
    GEMINI_TTS_MAX_SEGMENT_CHARS: int = 1200
    GEMINI_TTS_DEFAULT_VOICE: str = "Kore"

    # VIDEO & LOCAL AVATAR (Phase 3 — lightweight 2D renderer + FFmpeg)
    VIDEO_WIDTH: int = 1280
    VIDEO_HEIGHT: int = 720
    VIDEO_FPS: int = 15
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

    # LOCAL AI / VIDEO (Phase 3)
    LOCAL_AI_ENABLED: bool = False
    LOCAL_GPU_ENABLED: bool = False
    AVATAR_DEVICE: str = "cpu"
    FFMPEG_PATH: str = "ffmpeg"

    # LANGUAGE
    DEFAULT_LANGUAGE: str = "en"
    SUPPORTED_LANGUAGES: str = "en,hi,hinglish"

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
        "MISTRAL_API_KEY",
        "GROQ_API_KEY",
        "GEMINI_API_KEY",
        "R2_ACCOUNT_ID",
        "R2_ACCESS_KEY_ID",
        "R2_SECRET_ACCESS_KEY",
        "R2_BUCKET_NAME",
        "R2_ENDPOINT",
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
            "mistral": HealthStatus.READY if self.MISTRAL_API_KEY else HealthStatus.NOT_CONFIGURED,
            "groq": HealthStatus.READY if self.GROQ_API_KEY else HealthStatus.NOT_CONFIGURED,
            "gemini": HealthStatus.READY if self.GEMINI_API_KEY else HealthStatus.NOT_CONFIGURED,
            "email": HealthStatus.NOT_CONFIGURED,
        }
        return checks.get(service, HealthStatus.ERROR)

    def get_overall_health(self) -> dict[str, Any]:
        """Get configuration health status for all services (no secrets included)."""
        services = [
            "database",
            "auth",
            "r2",
            "nvidia",
            "mistral",
            "groq",
            "gemini",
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
            "mistral_ocr_enabled": self.MISTRAL_OCR_ENABLED,
            "embedding_model": self.MISTRAL_EMBEDDING_MODEL,
            "embedding_dim": self.MISTRAL_EMBEDDING_DIM,
            "gemini_tts_model": self.GEMINI_TTS_MODEL,
            "gemini_tts_fallback_model": self.GEMINI_TTS_FALLBACK_MODEL,
            "gemini_tts_free_tier_only": self.GEMINI_TTS_FREE_TIER_ONLY,
            "gemini_tts_free_tier_confirmed": self.GEMINI_TTS_FREE_TIER_CONFIRMED,
            "services": statuses,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
