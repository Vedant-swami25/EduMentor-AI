from fastapi import APIRouter
from sqlalchemy import text

from app.core.config import HealthStatus, get_settings
from app.db.connection import db
from app.services.storage.factory import get_storage_status

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
async def health_check() -> dict:
    """Configuration health summary (never exposes secret values)."""
    s = get_settings()
    report = s.get_overall_health()
    report["storage"] = get_storage_status()
    return report


@router.get("/ready")
async def readiness_check() -> dict:
    """Verify database connectivity cleanly without throwing when unconfigured."""
    if not db.is_connected:
        return {
            "status": HealthStatus.NOT_CONFIGURED.value,
            "database": HealthStatus.NOT_CONFIGURED.value,
        }
    try:
        async with db.session() as session:
            await session.execute(text("SELECT 1"))
        return {
            "status": HealthStatus.READY.value,
            "database": HealthStatus.READY.value,
        }
    except Exception as exc:
        return {
            "status": HealthStatus.ERROR.value,
            "database": HealthStatus.ERROR.value,
            "error": type(exc).__name__,
        }


@router.get("/live")
async def liveness_check() -> dict:
    """Liveness probe."""
    return {"status": "alive", "phase": 1}
