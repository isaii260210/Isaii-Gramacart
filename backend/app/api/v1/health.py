"""Health and readiness check endpoints."""

from fastapi import APIRouter

from app.core.config import get_settings
from app.core.database import check_database_health

router = APIRouter()


@router.get("/health", summary="API and database readiness check")
def get_health() -> dict[str, object]:
    """Return service liveness and safe database connectivity status."""
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "database": check_database_health(),
    }
