"""Analytics endpoints for Overview Dashboard, Temporal Trends, Aspect Analytics, and Emerging Radar."""

from typing import Optional

from fastapi import APIRouter, Query

from app.services import analytics_service, emerging_service

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/overview")
def overview_analytics(
    days: int = Query(default=90, ge=7, le=365),
    aspect: Optional[str] = Query(default=None),
):
    """Return KPIs, WoW deltas, sentiment timeline, release markers, and channel distribution."""
    return analytics_service.get_overview_analytics(days=days, aspect=aspect)


@router.get("/aspects")
def aspect_analytics(
    days: int = Query(default=90, ge=7, le=365),
    aspect: Optional[str] = Query(default=None),
):
    """Return detailed per-aspect sentiment, issue category breakdown, and weekly trend."""
    return analytics_service.get_aspect_analytics(days=days, aspect=aspect)


@router.get("/emerging")
def emerging_issues(
    recent_days: int = Query(default=14, ge=3, le=45),
    min_samples: int = Query(default=3, ge=1, le=20),
    include_hindsight: bool = Query(default=True),
):
    """Detect emerging, worsening, recurring, and improving aspects with Hindsight context."""
    return emerging_service.detect_emerging_issues(
        recent_days=recent_days,
        min_samples=min_samples,
        include_hindsight=include_hindsight,
    )
