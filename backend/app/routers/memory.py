"""Hindsight Memory Explorer endpoints (recall, reflect, and event traces)."""

from fastapi import APIRouter, HTTPException, Query
from pymongo import DESCENDING

from app.database import get_db
from app.models.schemas import MemoryEventOut, MemoryQueryRequest
from app.services.hindsight_service import HindsightService

router = APIRouter(prefix="/api/memory", tags=["memory"])


@router.post("/recall")
def memory_recall(payload: MemoryQueryRequest):
    """Execute a direct Hindsight recall query."""
    try:
        service = HindsightService()
        return service.recall(query=payload.query, related_entity_type="explorer_recall")
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/reflect")
def memory_reflect(payload: MemoryQueryRequest):
    """Execute a direct Hindsight reflect synthesis query."""
    try:
        service = HindsightService()
        return service.reflect(query=payload.query, related_entity_type="explorer_reflect")
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/events", response_model=list[MemoryEventOut])
def list_memory_events(limit: int = Query(default=30, ge=1, le=100)):
    """Return recent Hindsight retain/recall/reflect trace events."""
    db = get_db()
    return list(
        db["memory_events"]
        .find({}, {"_id": 0})
        .sort("created_at", DESCENDING)
        .limit(limit)
    )
