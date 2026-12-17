"""Decision, Outcome Tracker, Impact Analyzer, and Failure Prevention endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from app.models.schemas import (
    DecisionCreate,
    DecisionOut,
    DecisionStatusUpdate,
    DecisionValidateRequest,
    OutcomeCreate,
    OutcomeOut,
)
from app.rate_limit import rate_limit
from app.services import decision_service

router = APIRouter(prefix="/api/decisions", tags=["decisions"])


@router.get("", response_model=list[DecisionOut])
def get_decisions():
    """List all product decisions with their recorded outcomes."""
    return decision_service.list_decisions()


@router.post("/validate", dependencies=[Depends(rate_limit(20, 60))])
def validate_decision(payload: DecisionValidateRequest):
    """Check Hindsight memory for past failed/reverted approaches before creating a decision."""
    try:
        return decision_service.validate_proposed_decision(payload)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("", response_model=DecisionOut, status_code=201)
def create_decision(payload: DecisionCreate):
    """Create a new product decision and retain it in Hindsight."""
    return decision_service.create_decision(payload)


@router.patch("/{decision_id}", response_model=DecisionOut)
def update_decision_status(decision_id: UUID, payload: DecisionStatusUpdate):
    """Update the lifecycle status of a decision."""
    updated = decision_service.update_decision_status(decision_id, payload.status)
    if not updated:
        raise HTTPException(status_code=404, detail="Decision not found")
    return updated


@router.get("/{decision_id}/impact")
def get_decision_impact(decision_id: UUID, window_days: int = Query(default=14, ge=3, le=60)):
    """Compare feedback sentiment and complaint frequency before vs. after this decision."""
    impact = decision_service.compute_decision_impact(decision_id, window_days=window_days)
    if not impact:
        raise HTTPException(status_code=404, detail="Decision not found")
    return impact


@router.post("/{decision_id}/outcomes", response_model=OutcomeOut, status_code=201)
def record_decision_outcome(decision_id: UUID, payload: OutcomeCreate):
    """Record a decision's outcome & lessons learned and retain in Hindsight."""
    outcome = decision_service.record_outcome(decision_id, payload)
    if not outcome:
        raise HTTPException(status_code=404, detail="Decision not found")
    return outcome
