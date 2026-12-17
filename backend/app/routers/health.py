"""Health check endpoint verifying database, Groq, and Hindsight configuration."""

from fastapi import APIRouter

from app.config import get_settings
from app.database import check_db_health
from app.models.schemas import HealthResponse, ServiceStatus

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return service health and external dependency configuration status."""
    settings = get_settings()
    db_health = check_db_health()

    groq_status = (
        ServiceStatus(status="configured", detail=f"Model: {settings.groq_model}")
        if settings.groq_api_key
        else ServiceStatus(status="not_configured", detail="GROQ_API_KEY is not set")
    )

    hindsight_status = (
        ServiceStatus(
            status="configured",
            detail=f"Bank: {settings.hindsight_bank_id} @ {settings.hindsight_base_url}",
        )
        if settings.hindsight_api_key
        else ServiceStatus(status="not_configured", detail="HINDSIGHT_API_KEY is not set")
    )

    db_status = ServiceStatus(**db_health)
    overall = "ok" if db_status.status == "connected" else "degraded"

    return HealthResponse(
        status=overall,
        app=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database=db_status,
        groq=groq_status,
        hindsight=hindsight_status,
    )
