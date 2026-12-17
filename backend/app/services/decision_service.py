"""Decision, Outcome, Impact Analysis, and Historical Failure Prevention service."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import logging
import re
from typing import Any, Optional
from uuid import UUID, uuid4

from pymongo import DESCENDING, ReturnDocument

from app.cache import invalidate_analytics_cache
from app.database import get_db
from app.models.schemas import (
    DecisionCreate,
    DecisionStatus,
    DecisionValidateRequest,
    OutcomeCreate,
)
from app.services.groq_service import GroqService
from app.services.hindsight_service import HindsightService

logger = logging.getLogger(__name__)


def list_decisions() -> list[dict[str, Any]]:
    """Return all decisions ordered by newest first, with embedded outcomes."""
    db = get_db()
    return list(db["decisions"].find({}, {"_id": 0}).sort("created_at", DESCENDING))


def create_decision(
    payload: DecisionCreate,
    hindsight_service: Optional[HindsightService] = None,
) -> dict[str, Any]:
    """Create a product decision and retain it in Hindsight Cloud."""
    hindsight = hindsight_service or HindsightService()
    decision_id = uuid4()
    now = datetime.now(timezone.utc)

    decision_doc: dict[str, Any] = {
        "id": str(decision_id),
        "title": payload.title,
        "target_aspect": payload.target_aspect,
        "problem_statement": payload.problem_statement,
        "proposed_action": payload.proposed_action,
        "rationale": payload.rationale,
        "release_version": payload.release_version,
        "release_date": payload.release_date,
        "override_warning": payload.override_warning,
        "status": "proposed",
        "ai_recommended": payload.ai_recommended,
        "is_synthetic": payload.is_synthetic,
        "created_at": now,
        "updated_at": now,
        "outcomes": [],
    }

    db = get_db()
    db["decisions"].insert_one({**decision_doc})
    invalidate_analytics_cache()

    try:
        memory_text = HindsightService.format_decision_memory(
            title=decision_doc["title"],
            target_aspect=decision_doc["target_aspect"],
            problem_statement=decision_doc["problem_statement"],
            proposed_action=decision_doc["proposed_action"],
            rationale=decision_doc["rationale"],
            status=decision_doc["status"],
        )
        tags = ["decision", decision_doc["target_aspect"]]
        if payload.is_synthetic:
            tags.append("synthetic")

        hindsight.retain(
            content=memory_text,
            context=f"Product decision for {decision_doc['target_aspect']}",
            tags=tags,
            document_id=f"decision-{decision_id}",
            related_entity_type="decision",
            related_entity_id=decision_id,
        )
    except Exception:
        logger.warning("Hindsight retain failed for decision %s", decision_id, exc_info=True)

    return decision_doc


def update_decision_status(decision_id: UUID, status: DecisionStatus) -> Optional[dict[str, Any]]:
    """Update a decision's lifecycle status."""
    db = get_db()
    updated = db["decisions"].find_one_and_update(
        {"id": str(decision_id)},
        {"$set": {"status": status, "updated_at": datetime.now(timezone.utc)}},
        projection={"_id": 0},
        return_document=ReturnDocument.AFTER,
    )
    if updated:
        invalidate_analytics_cache()
    return updated


def record_outcome(
    decision_id: UUID,
    payload: OutcomeCreate,
    hindsight_service: Optional[HindsightService] = None,
) -> Optional[dict[str, Any]]:
    """Record a decision's real-world outcome and retain lessons learned in Hindsight."""
    hindsight = hindsight_service or HindsightService()
    db = get_db()

    decision = db["decisions"].find_one({"id": str(decision_id)}, {"_id": 0})
    if not decision:
        return None

    outcome_id = uuid4()
    outcome_doc: dict[str, Any] = {
        "id": str(outcome_id),
        "decision_id": str(decision_id),
        "outcome_status": payload.outcome_status,
        "impact_summary": payload.impact_summary,
        "metric_delta": payload.metric_delta,
        "lessons_learned": payload.lessons_learned,
        "hindsight_retained": False,
        "memory_status": "requested",
        "recorded_at": datetime.now(timezone.utc),
    }

    db["decisions"].update_one(
        {"id": str(decision_id)},
        {
            "$push": {"outcomes": {"$each": [outcome_doc], "$position": 0}},
            "$set": {"updated_at": datetime.now(timezone.utc)},
        },
    )

    retained = False
    memory_status = "failed"
    try:
        memory_text = HindsightService.format_outcome_memory(
            decision_title=decision["title"],
            target_aspect=decision["target_aspect"],
            outcome_status=payload.outcome_status,
            impact_summary=payload.impact_summary,
            metric_delta=payload.metric_delta,
            lessons_learned=payload.lessons_learned,
        )
        retain_res = hindsight.retain(
            content=memory_text,
            context=f"Outcome for decision {decision['title']}",
            tags=["outcome", payload.outcome_status, decision["target_aspect"]],
            document_id=f"outcome-{outcome_id}",
            related_entity_type="outcome",
            related_entity_id=outcome_id,
        )
        memory_status = retain_res.get("memory_status", "available")
        retained = memory_status == "available"
        db["decisions"].update_one(
            {"id": str(decision_id), "outcomes.id": str(outcome_id)},
            {
                "$set": {
                    "outcomes.$.hindsight_retained": retained,
                    "outcomes.$.memory_status": memory_status,
                }
            },
        )
    except Exception:
        logger.warning("Hindsight retain failed for outcome %s", outcome_id, exc_info=True)
        db["decisions"].update_one(
            {"id": str(decision_id), "outcomes.id": str(outcome_id)},
            {"$set": {"outcomes.$.memory_status": "failed"}},
        )

    outcome_doc["hindsight_retained"] = retained
    outcome_doc["memory_status"] = memory_status
    invalidate_analytics_cache()
    return outcome_doc


def compute_decision_impact(decision_id: UUID, window_days: int = 14) -> Optional[dict[str, Any]]:
    """Compare aspect feedback metrics before and after a decision's release/creation date."""
    db = get_db()
    decision = db["decisions"].find_one({"id": str(decision_id)}, {"_id": 0})
    if not decision:
        return None

    pivot: datetime = decision.get("release_date") or decision["created_at"]
    if pivot.tzinfo is None:
        pivot = pivot.replace(tzinfo=timezone.utc)

    before_start = pivot - timedelta(days=window_days)
    after_end = pivot + timedelta(days=window_days)
    target_aspect = decision["target_aspect"]

    def _window_metrics(start: datetime, end: datetime, inclusive_end: bool = False) -> dict[str, Any]:
        time_cond = {"$gte": start, "$lte": end} if inclusive_end else {"$gte": start, "$lt": end}
        rows = list(
            db["feedback_items"].aggregate(
                [
                    {"$match": {"created_at": time_cond}},
                    {"$unwind": "$aspects"},
                    {
                        "$match": {
                            "aspects.aspect_name": re.compile(f"^{re.escape(target_aspect)}$", re.IGNORECASE)
                        }
                    },
                    {
                        "$group": {
                            "_id": None,
                            "total_count": {"$sum": 1},
                            "negative_count": {
                                "$sum": {"$cond": [{"$eq": ["$aspects.sentiment", "negative"]}, 1, 0]}
                            },
                            "positive_count": {
                                "$sum": {"$cond": [{"$eq": ["$aspects.sentiment", "positive"]}, 1, 0]}
                            },
                            "avg_sentiment": {"$avg": "$aspects.sentiment_score"},
                        }
                    },
                ]
            )
        )
        if not rows:
            return {"total_count": 0, "negative_count": 0, "positive_count": 0, "avg_sentiment": None, "complaint_rate_pct": None}
        r = rows[0]
        total = r["total_count"]
        neg = r["negative_count"]
        return {
            "total_count": total,
            "negative_count": neg,
            "positive_count": r["positive_count"],
            "avg_sentiment": round(r["avg_sentiment"], 3) if r.get("avg_sentiment") is not None else None,
            "complaint_rate_pct": round((neg / total) * 100.0, 1) if total > 0 else None,
        }

    before = _window_metrics(before_start, pivot, inclusive_end=False)
    after = _window_metrics(pivot, after_end, inclusive_end=True)

    sentiment_delta: Optional[float] = None
    if before["avg_sentiment"] is not None and after["avg_sentiment"] is not None:
        sentiment_delta = round(after["avg_sentiment"] - before["avg_sentiment"], 3)

    complaint_rate_delta: Optional[float] = None
    if before["complaint_rate_pct"] is not None and after["complaint_rate_pct"] is not None:
        complaint_rate_delta = round(after["complaint_rate_pct"] - before["complaint_rate_pct"], 1)

    return {
        "decision_id": str(decision_id),
        "title": decision["title"],
        "target_aspect": target_aspect,
        "release_version": decision.get("release_version"),
        "pivot_date": pivot.isoformat(),
        "window_days": window_days,
        "before": before,
        "after": after,
        "sentiment_delta": sentiment_delta,
        "complaint_rate_delta_pct": complaint_rate_delta,
        "disclaimer": (
            "Observed before/after metric shift around the intervention date. "
            "Temporal association alone does not prove causation."
        ),
    }


def validate_proposed_decision(
    payload: DecisionValidateRequest,
    hindsight_service: Optional[HindsightService] = None,
    groq_service: Optional[GroqService] = None,
) -> dict[str, Any]:
    """Check Hindsight memory and historical decisions for past failures before finalizing."""
    hindsight = hindsight_service or HindsightService()
    groq = groq_service or GroqService()
    db = get_db()

    query = (
        f"Past decisions, reverted changes, and unsuccessful outcomes for aspect "
        f"'{payload.target_aspect}' related to: {payload.title}. {payload.proposed_action}"
    )
    reflect_query = (
        f"We are considering '{payload.title}' ({payload.proposed_action}) for {payload.target_aspect}. "
        "Were similar approaches tried or reverted before, and what failed or worked instead?"
    )

    with ThreadPoolExecutor(max_workers=2) as pool:
        recall_fut = pool.submit(
            hindsight.recall,
            query=query,
            max_tokens=1536,
            budget="low",
            related_entity_type="decision_validate",
        )
        reflect_fut = pool.submit(
            hindsight.reflect,
            query=reflect_query,
            budget="low",
            related_entity_type="decision_validate",
        )
        recall_res = recall_fut.result()
        reflect_res = reflect_fut.result()

    recalled_items = recall_res.get("results") or []
    reflection_text = reflect_res.get("text") or ""

    # Fetch genuine matching historical decisions from MongoDB for exact IDs/titles
    matching_decisions = list(
        db["decisions"].find(
            {"target_aspect": re.compile(f"^{re.escape(payload.target_aspect)}$", re.IGNORECASE)},
            {"_id": 0},
        ).sort("created_at", DESCENDING)
    )

    referenced_decisions: list[dict[str, Any]] = []
    unsuccessful_approaches: list[dict[str, Any]] = []

    for dec in matching_decisions:
        outcomes = dec.get("outcomes") or []
        is_failed = dec.get("status") == "reverted" or any(
            o.get("outcome_status") in {"unsuccessful", "partially_successful"} for o in outcomes
        )
        summary_entry = {
            "id": dec["id"],
            "title": dec["title"],
            "status": dec["status"],
            "target_aspect": dec["target_aspect"],
            "outcomes": [
                {
                    "outcome_status": o["outcome_status"],
                    "metric_delta": o.get("metric_delta", ""),
                    "lessons_learned": o["lessons_learned"],
                }
                for o in outcomes
            ],
        }
        referenced_decisions.append(summary_entry)
        if is_failed:
            unsuccessful_approaches.append(summary_entry)

    # Check if Hindsight recalled any UNSUCCESSFUL APPROACH WARNING or reverted/failed mentions
    recalled_texts = [str(r.get("text") or r.get("content") or "") for r in recalled_items]
    hindsight_flag = any(
        kw in (reflection_text + " " + " ".join(recalled_texts)).lower()
        for kw in ("unsuccessful", "reverted", "failed", "drop-off", "warning")
    )

    has_warning = bool(unsuccessful_approaches) or (hindsight_flag and bool(recalled_items))
    risk_level = "high" if unsuccessful_approaches else ("medium" if has_warning else "low")

    warning_summary = ""
    alternative_recommendation = ""
    if has_warning:
        evidence_lines = [f"Hindsight Reflect: {reflection_text}"]
        for item in unsuccessful_approaches:
            lessons = "; ".join(o["lessons_learned"] for o in item["outcomes"])
            evidence_lines.append(
                f"Past Decision [{item['id']}] '{item['title']}' (status={item['status']}): {lessons}"
            )
        for text in recalled_texts[:4]:
            evidence_lines.append(f"Recalled Memory: {text}")

        synthesis = groq.synthesize_decision_warning(
            title=payload.title,
            target_aspect=payload.target_aspect,
            proposed_action=payload.proposed_action,
            historical_evidence="\n".join(evidence_lines),
        )
        warning_summary = synthesis["warning_summary"]
        alternative_recommendation = synthesis["alternative_recommendation"]

    return {
        "has_warning": has_warning,
        "risk_level": risk_level,
        "warning_summary": warning_summary,
        "alternative_recommendation": alternative_recommendation,
        "referenced_decisions": referenced_decisions,
        "unsuccessful_approaches": unsuccessful_approaches,
        "hindsight_reflection": reflection_text,
        "recalled_items": recalled_items[:6],
        "recall_latency_ms": recall_res.get("latency_ms", 0),
        "reflect_latency_ms": reflect_res.get("latency_ms", 0),
    }
