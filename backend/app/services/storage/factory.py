from pathlib import Path
from typing import Any

from app.core.config import HealthStatus, settings
from app.services.storage.interface import StorageService
from app.services.storage.local_adapter import LocalStorageAdapter


def get_storage_status() -> dict[str, Any]:
    """Return validated storage configuration status without exposing secrets or raw drive paths."""
    backend = settings.STORAGE_BACKEND.lower().strip()
    r2_status = settings.get_r2_status()

    if backend == "local":
        root_str = settings.LOCAL_STORAGE_ROOT
        if not root_str:
            active_status = HealthStatus.NOT_CONFIGURED
            root_accessible = False
        else:
            root_path = Path(root_str)
            root_accessible = root_path.exists() and root_path.is_dir()
            active_status = HealthStatus.READY if root_accessible else HealthStatus.ERROR
        return {
            "backend": backend,
            "status": active_status.value,
            "root_configured": bool(root_str),
            "root_accessible": root_accessible,
            "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
            "r2_status": r2_status.value,
        }

    if backend == "r2":
        return {
            "backend": backend,
            "status": r2_status.value,
            "root_configured": bool(settings.R2_BUCKET_NAME),
            "root_accessible": r2_status == HealthStatus.READY,
            "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
            "r2_status": r2_status.value,
        }

    return {
        "backend": backend,
        "status": HealthStatus.ERROR.value,
        "root_configured": False,
        "root_accessible": False,
        "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
        "r2_status": r2_status.value,
    }


def get_storage_service() -> StorageService:
    """Instantiate the configured StorageService adapter.

    Future cloud providers (``r2``, ``backblaze``, ``s3``) plug in here via lazy
    imports so local mode never imports or requires cloud SDKs.
    """
    backend = settings.STORAGE_BACKEND.lower().strip()

    if backend == "local":
        return LocalStorageAdapter(root_path=settings.LOCAL_STORAGE_ROOT)

    if backend == "r2":
        if settings.get_r2_status() != HealthStatus.READY:
            raise RuntimeError(
                "Cloudflare R2 storage selected but R2 credentials are NOT_CONFIGURED or incomplete."
            )
        from app.services.storage.r2_adapter import R2StorageAdapter

        assert settings.R2_ACCOUNT_ID is not None
        assert settings.R2_ACCESS_KEY_ID is not None
        assert settings.R2_SECRET_ACCESS_KEY is not None
        assert settings.R2_BUCKET_NAME is not None
        return R2StorageAdapter(
            account_id=settings.R2_ACCOUNT_ID,
            access_key_id=settings.R2_ACCESS_KEY_ID,
            secret_access_key=settings.R2_SECRET_ACCESS_KEY,
            bucket_name=settings.R2_BUCKET_NAME,
            endpoint_url=settings.R2_ENDPOINT,
        )

    if backend in {"backblaze", "b2", "s3"}:
        raise NotImplementedError(
            f"Storage backend '{backend}' is reserved for future cloud adapter implementation."
        )

    raise ValueError(f"Unsupported STORAGE_BACKEND: '{backend}'")
