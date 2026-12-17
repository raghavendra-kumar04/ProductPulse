"""Customer feedback inbox, ingestion, and synthetic seeding endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query

from app.cache import invalidate_analytics_cache
from app.config import get_settings
from app.models.schemas import (
    FeedbackCreate,
    FeedbackImportRequest,
    FeedbackImportResponse,
    FeedbackOut,
)
from app.rate_limit import rate_limit
from app.seed.synthetic_data import seed_synthetic_data
from app.services import feedback_service

router = APIRouter(prefix="/api/feedback", tags=["feedback"])


@router.get("", response_model=list[FeedbackOut])
def get_feedback(
    aspect: Optional[str] = Query(default=None),
    sentiment: Optional[str] = Query(default=None),
    source: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
):
    """List customer feedback items with optional filters."""
    return feedback_service.list_feedback(
        aspect=aspect,
        sentiment=sentiment,
        source=source,
        search=search,
        limit=limit,
    )


@router.post("", response_model=FeedbackOut, status_code=201)
def submit_feedback(payload: FeedbackCreate):
    """Ingest feedback, run Groq ABSA, save to MongoDB, and retain in Hindsight."""
    try:
        return feedback_service.create_feedback(payload)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/import", response_model=FeedbackImportResponse, status_code=201, dependencies=[Depends(rate_limit(10, 60))])
def import_feedback_batch(payload: FeedbackImportRequest):
    """Process a batch of external feedback items through Groq ABSA, MongoDB, and Hindsight."""
    imported: list[dict] = []
    errors: list[str] = []

    for idx, item in enumerate(payload.items, start=1):
        try:
            created = feedback_service.create_feedback(item)
            imported.append(created)
        except Exception as exc:
            errors.append(f"Row {idx}: {exc}")

    return FeedbackImportResponse(
        imported_count=len(imported),
        failed_count=len(errors),
        items=imported,
        errors=errors,
    )


@router.post("/seed", dependencies=[Depends(rate_limit(5, 60))])
def load_synthetic_data(
    force: bool = Query(default=False),
    x_admin_token: Optional[str] = Header(default=None),
):
    """Load clearly labeled 90-day synthetic feedback, releases, decisions, and outcomes."""
    settings = get_settings()
    if settings.environment == "production" and force and not settings.admin_seed_token:
        raise HTTPException(
            status_code=403,
            detail="Destructive seed reset requires ADMIN_SEED_TOKEN in production.",
        )
    if settings.admin_seed_token and x_admin_token != settings.admin_seed_token:
        raise HTTPException(status_code=403, detail="Invalid or missing X-Admin-Token.")
    try:
        res = seed_synthetic_data(force=force)
        invalidate_analytics_cache()
        return res
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
