"""Emerging Issue Radar: window-over-window MongoDB detection + Hindsight historical context."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import logging
from typing import Any, Optional

from app.cache import cache_get, cache_set
from app.database import get_db
from app.services.hindsight_service import HindsightService

logger = logging.getLogger(__name__)


def _window_aspect_stats(start: datetime, end: datetime) -> dict[str, dict[str, Any]]:
    """Aggregate aspect metrics in [start, end) from MongoDB."""
    db = get_db()
    rows = list(
        db["feedback_items"].aggregate(
            [
                {"$match": {"created_at": {"$gte": start, "$lt": end}}},
                {"$unwind": "$aspects"},
                {
                    "$group": {
                        "_id": "$aspects.aspect_name",
                        "total_count": {"$sum": 1},
                        "negative_count": {
                            "$sum": {"$cond": [{"$eq": ["$aspects.sentiment", "negative"]}, 1, 0]}
                        },
                        "avg_sentiment": {"$avg": "$aspects.sentiment_score"},
                        "channels": {"$addToSet": "$source"},
                        "evidence_quotes": {"$push": "$aspects.evidence_quote"},
                    }
                },
            ]
        )
    )
    return {
        r["_id"]: {
            "total_count": r["total_count"],
            "negative_count": r["negative_count"],
            "avg_sentiment": round(r.get("avg_sentiment") or 0.0, 3),
            "channels": sorted(r.get("channels") or []),
            "evidence_quotes": [q for q in (r.get("evidence_quotes") or []) if q][:2],
        }
        for r in rows
    }


def detect_emerging_issues(
    recent_days: int = 14,
    min_samples: int = 3,
    include_hindsight: bool = True,
    hindsight_service: Optional[HindsightService] = None,
) -> dict[str, Any]:
    """Detect emerging, worsening, recurring, and improving product aspects."""
    cache_key = f"emerging:{recent_days}:{min_samples}:{include_hindsight}"
    if hindsight_service is None:
        cached = cache_get(cache_key)
        if cached is not None:
            return cached

    now = datetime.now(timezone.utc)
    recent_start = now - timedelta(days=recent_days)
    prior_start = now - timedelta(days=recent_days * 2)

    recent_map = _window_aspect_stats(recent_start, now)
    prior_map = _window_aspect_stats(prior_start, recent_start)

    all_aspects = sorted(set(recent_map.keys()) | set(prior_map.keys()))
    radar_items: list[dict[str, Any]] = []

    for aspect in all_aspects:
        rec = recent_map.get(
            aspect,
            {"total_count": 0, "negative_count": 0, "avg_sentiment": 0.0, "channels": [], "evidence_quotes": []},
        )
        pri = prior_map.get(
            aspect,
            {"total_count": 0, "negative_count": 0, "avg_sentiment": 0.0, "channels": [], "evidence_quotes": []},
        )

        # Require minimum sample size to avoid noisy single-item alerts
        if rec["total_count"] < min_samples and pri["total_count"] < min_samples:
            continue

        rec_neg = rec["negative_count"]
        pri_neg = pri["negative_count"]
        sentiment_delta = round(rec["avg_sentiment"] - pri["avg_sentiment"], 3)

        if pri_neg == 0:
            growth_rate_pct: Optional[float] = None
        else:
            growth_rate_pct = round(((rec_neg - pri_neg) / pri_neg) * 100.0, 1)

        # Classify signal
        if pri_neg == 0 and rec_neg >= min_samples:
            signal = "newly_emerging"
            severity = "high"
            recommendation = f"Investigate newly emerging complaints in {aspect} across {', '.join(rec['channels'])}."
        elif pri_neg > 0 and rec_neg >= pri_neg * 1.5 and rec_neg >= min_samples:
            signal = "rapid_increase"
            severity = "high"
            recommendation = f"Triage {aspect} spike (+{growth_rate_pct}% negative complaints); check recent releases."
        elif sentiment_delta <= -0.15 and rec_neg >= min_samples:
            signal = "growing_negative"
            severity = "medium"
            recommendation = f"Address declining sentiment in {aspect} (delta {sentiment_delta:+.2f})."
        elif rec_neg >= min_samples and pri_neg >= min_samples and rec["avg_sentiment"] < -0.2:
            signal = "recurring_historical"
            severity = "medium"
            recommendation = f"Review Hindsight history for {aspect} before proposing a fix—persistent complaint pattern."
        elif sentiment_delta >= 0.15 or (pri_neg >= min_samples and rec_neg <= pri_neg * 0.6):
            signal = "improving"
            severity = "low"
            recommendation = f"Monitor {aspect} recovery; recent changes appear correlated with improved sentiment."
        else:
            continue

        priority_score = round(
            (rec_neg * 2.0) + max(0.0, -rec["avg_sentiment"] * 5.0) + (3.0 if severity == "high" else 1.0),
            2,
        )

        radar_items.append(
            {
                "aspect_name": aspect,
                "signal": signal,
                "severity": severity,
                "priority_score": priority_score,
                "recent_total": rec["total_count"],
                "recent_negative": rec_neg,
                "prior_total": pri["total_count"],
                "prior_negative": pri_neg,
                "growth_rate_pct": growth_rate_pct,
                "recent_avg_sentiment": rec["avg_sentiment"],
                "prior_avg_sentiment": pri["avg_sentiment"],
                "sentiment_delta": sentiment_delta,
                "affected_channels": rec["channels"],
                "evidence_quotes": rec["evidence_quotes"],
                "recommendation": recommendation,
                "historical_context": [],
            }
        )

    radar_items.sort(key=lambda x: x["priority_score"], reverse=True)

    # Enrich top 4 non-improving items concurrently with Hindsight recall (non-fatal)
    if include_hindsight:
        hs = hindsight_service or HindsightService()
        targets = [item for item in radar_items if item["signal"] != "improving"][:4]

        def _fetch_context(item: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
            try:
                res = hs.recall(
                    query=f"Historical complaints, decisions, and outcomes for {item['aspect_name']}",
                    max_tokens=768,
                    budget="low",
                    related_entity_type="emerging_radar",
                )
                snippets = [
                    str(r.get("text") or r.get("content") or "")
                    for r in (res.get("results") or [])[:2]
                ]
                return item, [s for s in snippets if s]
            except Exception:
                logger.debug("Hindsight recall skipped for emerging aspect %s", item["aspect_name"])
                return item, []

        if targets:
            with ThreadPoolExecutor(max_workers=len(targets)) as pool:
                for item, snippets in pool.map(_fetch_context, targets):
                    item["historical_context"] = snippets

    result = {
        "recent_days": recent_days,
        "min_samples": min_samples,
        "items": radar_items,
    }
    if hindsight_service is None:
        cache_set(cache_key, result, ttl_seconds=60)
    return result
