"""Feedback ingestion, Aspect-Based Sentiment Analysis, and listing service (MongoDB)."""

from datetime import datetime, timezone
import logging
import re
from typing import Any, Optional
from uuid import UUID, uuid4

from pymongo import DESCENDING

from app.cache import invalidate_analytics_cache
from app.database import get_db
from app.models.schemas import FeedbackCreate
from app.services.groq_service import GroqService
from app.services.hindsight_service import HindsightService

logger = logging.getLogger(__name__)


def create_feedback(
    payload: FeedbackCreate,
    groq_service: Optional[GroqService] = None,
    hindsight_service: Optional[HindsightService] = None,
) -> dict[str, Any]:
    """Analyze feedback with Groq, persist to MongoDB, and retain in Hindsight."""
    groq = groq_service or GroqService()
    hindsight = hindsight_service or HindsightService()

    analysis = groq.analyze_feedback(
        raw_text=payload.raw_text,
        source=payload.source,
        customer_segment=payload.customer_segment,
    )

    feedback_id = uuid4()
    now = datetime.now(timezone.utc)
    aspect_docs: list[dict[str, Any]] = [
        {
            "id": str(uuid4()),
            "feedback_id": str(feedback_id),
            "aspect_name": aspect.aspect_name,
            "sentiment": aspect.sentiment,
            "sentiment_score": aspect.sentiment_score,
            "evidence_quote": aspect.evidence_quote,
            "issue_category": aspect.issue_category,
        }
        for aspect in analysis.aspects
    ]

    feedback_doc: dict[str, Any] = {
        "id": str(feedback_id),
        "source": payload.source,
        "customer_segment": payload.customer_segment,
        "raw_text": payload.raw_text,
        "overall_sentiment": analysis.overall_sentiment,
        "sentiment_score": analysis.sentiment_score,
        "summary": analysis.summary,
        "is_synthetic": payload.is_synthetic,
        "hindsight_retained": False,
        "memory_status": "requested",
        "created_at": now,
        "aspects": aspect_docs,
    }

    db = get_db()
    db["feedback_items"].insert_one({**feedback_doc})

    # Retain in Hindsight Cloud (non-fatal if Hindsight is unavailable)
    retained = False
    memory_status = "failed"
    try:
        memory_text = HindsightService.format_feedback_memory(
            source=payload.source,
            customer_segment=payload.customer_segment,
            overall_sentiment=analysis.overall_sentiment,
            summary=analysis.summary,
            aspects=[a.model_dump() for a in analysis.aspects],
        )
        tags = ["feedback", payload.source, payload.customer_segment]
        if payload.is_synthetic:
            tags.append("synthetic")

        retain_res = hindsight.retain(
            content=memory_text,
            context=f"Customer feedback from {payload.source}",
            tags=tags,
            document_id=f"feedback-{feedback_id}",
            related_entity_type="feedback",
            related_entity_id=feedback_id,
        )
        memory_status = retain_res.get("memory_status", "available")
        retained = memory_status == "available"
        db["feedback_items"].update_one(
            {"id": str(feedback_id)},
            {"$set": {"hindsight_retained": retained, "memory_status": memory_status}},
        )
    except Exception:
        logger.warning("Hindsight retain failed for feedback %s", feedback_id, exc_info=True)
        db["feedback_items"].update_one(
            {"id": str(feedback_id)},
            {"$set": {"memory_status": "failed"}},
        )

    feedback_doc["hindsight_retained"] = retained
    feedback_doc["memory_status"] = memory_status
    invalidate_analytics_cache()
    return feedback_doc


def list_feedback(
    aspect: Optional[str] = None,
    sentiment: Optional[str] = None,
    source: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List feedback items with optional filters and embedded aspect breakdowns."""
    query: dict[str, Any] = {}

    if sentiment:
        query["overall_sentiment"] = sentiment
    if source:
        query["source"] = source
    if search:
        pattern = re.compile(re.escape(search), re.IGNORECASE)
        query["$or"] = [{"raw_text": pattern}, {"summary": pattern}]
    if aspect:
        query["aspects.aspect_name"] = re.compile(f"^{re.escape(aspect)}$", re.IGNORECASE)

    db = get_db()
    return list(
        db["feedback_items"]
        .find(query, {"_id": 0})
        .sort("created_at", DESCENDING)
        .limit(limit)
    )
