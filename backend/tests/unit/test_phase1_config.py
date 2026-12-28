import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import LOCKED_PRIMARY_MODEL, HealthStatus, Settings
from app.core.security import hash_password, verify_password
from app.db.connection import db
from app.main import create_app
from app.services.interfaces import (
    AIOrchestrator,
    AssessmentService,
    AvatarService,
    LearningStateService,
    RAGService,
    RoadmapService,
    StorageService,
    TeachingEngine,
    VideoService,
)
from app.services.storage.factory import get_storage_service, get_storage_status


def test_locked_nemotron_model_id():
    s = Settings(_env_file=None)
    assert LOCKED_PRIMARY_MODEL == "nvidia/nemotron-3.5-super-vl-120b-a12b"
    assert s.NVIDIA_API_MODEL == "nvidia/nemotron-3.5-super-vl-120b-a12b"


def test_no_openai_required_in_phase1_settings():
    s = Settings(_env_file=None)
    assert not hasattr(s, "OPENAI_API_KEY")
    report = s.get_overall_health()
    assert "openai" not in report["services"]


def test_config_status_reporting_without_secrets():
    s = Settings(
        _env_file=None,
        DATABASE_URL=None,
        JWT_SECRET=None,
        R2_ACCOUNT_ID="acct",
        R2_ACCESS_KEY_ID=None,
        NVIDIA_API_KEY=None,
    )
    assert s.get_service_status("database") == HealthStatus.NOT_CONFIGURED
    assert s.get_service_status("auth") == HealthStatus.NOT_CONFIGURED
    assert s.get_service_status("r2") == HealthStatus.ERROR  # partial R2 config
    assert s.get_service_status("nvidia") == HealthStatus.NOT_CONFIGURED

    report = s.get_overall_health()
    assert report["status"] == HealthStatus.NOT_CONFIGURED.value
    assert "acct" not in str(report)


def test_config_short_jwt_secret_reports_error():
    s = Settings(_env_file=None, JWT_SECRET="too-short")
    assert s.get_service_status("auth") == HealthStatus.ERROR


def test_password_hashing_roundtrip():
    hashed = hash_password("StrongPass123")
    assert hashed != "StrongPass123"
    assert verify_password("StrongPass123", hashed) is True
    assert verify_password("WrongPass123", hashed) is False


def test_expired_jwt_raises_value_error():
    from datetime import timedelta

    from app.core.security import create_access_token, decode_token

    expired = create_access_token("user-123", expires_delta=timedelta(seconds=-10))
    with pytest.raises(ValueError, match="Token has expired"):
        decode_token(expired)


def test_neon_asyncpg_url_normalization():
    import ssl

    from app.db.connection import prepare_asyncpg_connection

    pooled_url = (
        "postgresql://user:pass@ep-cool-pooler.us-east-2.aws.neon.tech/neondb"
        "?sslmode=require&channel_binding=require"
    )
    norm_pooled, args_pooled = prepare_asyncpg_connection(pooled_url)
    assert norm_pooled.startswith("postgresql+asyncpg://")
    assert "sslmode" not in norm_pooled
    assert "channel_binding" not in norm_pooled
    assert isinstance(args_pooled["ssl"], ssl.SSLContext)
    assert args_pooled["statement_cache_size"] == 0

    direct_url = (
        "postgres://user:pass@ep-cool.us-east-2.aws.neon.tech/neondb"
        "?sslmode=require"
    )
    norm_direct, args_direct = prepare_asyncpg_connection(direct_url)
    assert norm_direct.startswith("postgresql+asyncpg://")
    assert isinstance(args_direct["ssl"], ssl.SSLContext)
    assert "statement_cache_size" not in args_direct


def test_storage_status_unconfigured_r2(monkeypatch):
    from app.core import config as cfg

    monkeypatch.setattr(cfg.settings, "STORAGE_BACKEND", "r2")
    monkeypatch.setattr(cfg.settings, "R2_ACCOUNT_ID", None)
    monkeypatch.setattr(cfg.settings, "R2_ACCESS_KEY_ID", None)
    monkeypatch.setattr(cfg.settings, "R2_SECRET_ACCESS_KEY", None)
    monkeypatch.setattr(cfg.settings, "R2_BUCKET_NAME", None)

    status = get_storage_status()
    assert status["r2_status"] == HealthStatus.NOT_CONFIGURED.value
    assert status["status"] == HealthStatus.NOT_CONFIGURED.value

    with pytest.raises(RuntimeError, match="NOT_CONFIGURED"):
        get_storage_service()


def test_future_phase_interfaces_exist():
    for iface in (
        AIOrchestrator,
        TeachingEngine,
        RAGService,
        AssessmentService,
        RoadmapService,
        AvatarService,
        VideoService,
        LearningStateService,
        StorageService,
    ):
        assert iface is not None


@pytest.mark.asyncio
async def test_app_starts_without_database_url():
    """App starts cleanly and reports NOT_CONFIGURED on /health/ready when DB is unset."""
    assert db is not None
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        live = await ac.get("/api/v1/health/live")
        assert live.status_code == 200
        assert live.json()["status"] == "alive"

        health = await ac.get("/api/v1/health")
        assert health.status_code == 200
        body = health.json()
        assert body["phase"] == 5
        assert body["primary_model_locked"] == "nvidia/nemotron-3.5-super-vl-120b-a12b"
        assert body["embedding_model"] == "jina-embeddings-v5-text-small"
        assert body["embedding_dim"] == 1024
        assert body["reranker_model"] == "jina-reranker-v3.5"
        assert body["ocr_provider"] == "local"
        assert body["ocr_engine"] == "tesseract"
        assert body["ocr_available"] is True
        assert body["tts_provider"] == "local"
        assert body["tts_model"] == "mithi-v1-edge"
        assert body["stt_provider"] == "local"
        assert body["stt_model"] == "whisper-small"
        assert body["stt_compute_type"] == "int8"
        assert "gemini_tts_model" not in body
        assert "storage" in body

        # Legacy unmounted routes remain 404; Phase 2 teaching routes require auth
        docs_res = await ac.get("/api/v1/documents")
        assert docs_res.status_code == 404
        teach_legacy_res = await ac.post("/api/v1/teaching/topic", json={"topic": "gravity"})
        assert teach_legacy_res.status_code == 404
        teach_docs_res = await ac.get("/api/v1/teaching/documents")
        assert teach_docs_res.status_code == 401
