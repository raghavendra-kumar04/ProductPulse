"""MongoDB aggregation analytics for Overview, Temporal Trends, Aspect Analytics, and Assistant context."""

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from app.database import get_db


def _safe_pct_change(current: float, previous: float) -> Optional[float]:
    """Compute percentage change safely; return None when prior baseline is zero."""
    if previous == 0:
        return None
    return round(((current - previous) / abs(previous)) * 100.0, 1)


def get_overview_analytics(days: int = 90, aspect: Optional[str] = None) -> dict[str, Any]:
    """Compute overview KPIs, WoW deltas, sentiment timeline, release markers, and channel breakdown."""
    db = get_db()
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)

    fb_match: dict[str, Any] = {"created_at": {"$gte": cutoff}}
    if aspect:
        fb_match["aspects.aspect_name"] = aspect

    fb_agg = list(
        db["feedback_items"].aggregate(
            [
                {"$match": fb_match},
                {
                    "$group": {
                        "_id": None,
                        "total_feedback": {"$sum": 1},
                        "avg_sentiment_score": {"$avg": "$sentiment_score"},
                        "positive_count": {
                            "$sum": {"$cond": [{"$eq": ["$overall_sentiment", "positive"]}, 1, 0]}
                        },
                        "neutral_count": {
                            "$sum": {"$cond": [{"$eq": ["$overall_sentiment", "neutral"]}, 1, 0]}
                        },
                        "negative_count": {
                            "$sum": {"$cond": [{"$eq": ["$overall_sentiment", "negative"]}, 1, 0]}
                        },
                        "mixed_count": {
                            "$sum": {"$cond": [{"$eq": ["$overall_sentiment", "mixed"]}, 1, 0]}
                        },
                        "retained_feedback_count": {
                            "$sum": {"$cond": ["$hindsight_retained", 1, 0]}
                        },
                        "synthetic_feedback_count": {
                            "$sum": {"$cond": ["$is_synthetic", 1, 0]}
                        },
                    }
                },
            ]
        )
    )
    fb_stats = fb_agg[0] if fb_agg else {}

    # Week-over-Week comparison (last 7 days vs prior 7 days)
    w1_start = now - timedelta(days=7)
    w2_start = now - timedelta(days=14)
    wow_curr_match = {"created_at": {"$gte": w1_start}}
    wow_prev_match = {"created_at": {"$gte": w2_start, "$lt": w1_start}}
    if aspect:
        wow_curr_match["aspects.aspect_name"] = aspect
        wow_prev_match["aspects.aspect_name"] = aspect

    def _window_stats(match_filter: dict[str, Any]) -> dict[str, Any]:
        res = list(
            db["feedback_items"].aggregate(
                [
                    {"$match": match_filter},
                    {
                        "$group": {
                            "_id": None,
                            "count": {"$sum": 1},
                            "avg_sentiment": {"$avg": "$sentiment_score"},
                            "negative_count": {
                                "$sum": {"$cond": [{"$eq": ["$overall_sentiment", "negative"]}, 1, 0]}
                            },
                        }
                    },
                ]
            )
        )
        return res[0] if res else {"count": 0, "avg_sentiment": 0.0, "negative_count": 0}

    curr_w = _window_stats(wow_curr_match)
    prev_w = _window_stats(wow_prev_match)

    dec_agg = list(
        db["decisions"].aggregate(
            [
                {
                    "$group": {
                        "_id": None,
                        "total_decisions": {"$sum": 1},
                        "shipped_decisions": {
                            "$sum": {"$cond": [{"$eq": ["$status", "shipped"]}, 1, 0]}
                        },
                        "in_progress_decisions": {
                            "$sum": {"$cond": [{"$eq": ["$status", "in_progress"]}, 1, 0]}
                        },
                    }
                }
            ]
        )
    )
    dec_stats = dec_agg[0] if dec_agg else {}

    out_agg = list(
        db["decisions"].aggregate(
            [
                {"$unwind": "$outcomes"},
                {
                    "$group": {
                        "_id": None,
                        "total_outcomes": {"$sum": 1},
                        "successful_outcomes": {
                            "$sum": {
                                "$cond": [
                                    {"$eq": ["$outcomes.outcome_status", "successful"]},
                                    1,
                                    0,
                                ]
                            }
                        },
                        "unsuccessful_outcomes": {
                            "$sum": {
                                "$cond": [
                                    {"$eq": ["$outcomes.outcome_status", "unsuccessful"]},
                                    1,
                                    0,
                                ]
                            }
                        },
                    }
                },
            ]
        )
    )
    out_stats = out_agg[0] if out_agg else {}

    total_memory_events = db["memory_events"].count_documents({})

    top_aspects = list(
        db["feedback_items"].aggregate(
            [
                {"$match": fb_match},
                {"$unwind": "$aspects"},
                {
                    "$group": {
                        "_id": "$aspects.aspect_name",
                        "mention_count": {"$sum": 1},
                        "negative_count": {
                            "$sum": {
                                "$cond": [{"$eq": ["$aspects.sentiment", "negative"]}, 1, 0]
                            }
                        },
                        "positive_count": {
                            "$sum": {
                                "$cond": [{"$eq": ["$aspects.sentiment", "positive"]}, 1, 0]
                            }
                        },
                        "neutral_count": {
                            "$sum": {
                                "$cond": [{"$eq": ["$aspects.sentiment", "neutral"]}, 1, 0]
                            }
                        },
                        "avg_sentiment_score": {"$avg": "$aspects.sentiment_score"},
                    }
                },
                {
                    "$project": {
                        "_id": 0,
                        "aspect_name": "$_id",
                        "mention_count": 1,
                        "negative_count": 1,
                        "positive_count": 1,
                        "neutral_count": 1,
                        "avg_sentiment_score": {"$round": ["$avg_sentiment_score", 3]},
                    }
                },
                {"$sort": {"mention_count": -1, "avg_sentiment_score": 1}},
                {"$limit": 10},
            ]
        )
    )

    sentiment_trend = list(
        db["feedback_items"].aggregate(
            [
                {"$match": fb_match},
                {
                    "$group": {
                        "_id": {
                            "$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}
                        },
                        "count": {"$sum": 1},
                        "negative_count": {
                            "$sum": {"$cond": [{"$eq": ["$overall_sentiment", "negative"]}, 1, 0]}
                        },
                        "avg_sentiment": {"$avg": "$sentiment_score"},
                    }
                },
                {
                    "$project": {
                        "_id": 0,
                        "day": "$_id",
                        "count": 1,
                        "negative_count": 1,
                        "avg_sentiment": {"$round": ["$avg_sentiment", 3]},
                    }
                },
                {"$sort": {"day": 1}},
            ]
        )
    )

    channel_distribution = list(
        db["feedback_items"].aggregate(
            [
                {"$match": fb_match},
                {
                    "$group": {
                        "_id": "$source",
                        "total_count": {"$sum": 1},
                        "negative_count": {
                            "$sum": {"$cond": [{"$eq": ["$overall_sentiment", "negative"]}, 1, 0]}
                        },
                        "avg_sentiment_score": {"$avg": "$sentiment_score"},
                    }
                },
                {
                    "$project": {
                        "_id": 0,
                        "source": "$_id",
                        "total_count": 1,
                        "negative_count": 1,
                        "avg_sentiment_score": {"$round": ["$avg_sentiment_score", 3]},
                    }
                },
                {"$sort": {"negative_count": -1, "total_count": -1}},
            ]
        )
    )

    releases = list(
        db["releases"]
        .find({"release_date": {"$gte": cutoff}}, {"_id": 0})
        .sort("release_date", 1)
    )
    for rel in releases:
        if isinstance(rel.get("release_date"), datetime):
            rel["day"] = rel["release_date"].strftime("%Y-%m-%d")

    return {
        "days": days,
        "aspect_filter": aspect,
        "kpis": {
            "total_feedback": fb_stats.get("total_feedback", 0),
            "avg_sentiment_score": round(fb_stats.get("avg_sentiment_score", 0.0) or 0.0, 3),
            "retained_feedback_count": fb_stats.get("retained_feedback_count", 0),
            "synthetic_feedback_count": fb_stats.get("synthetic_feedback_count", 0),
            "total_decisions": dec_stats.get("total_decisions", 0),
            "shipped_decisions": dec_stats.get("shipped_decisions", 0),
            "in_progress_decisions": dec_stats.get("in_progress_decisions", 0),
            "total_outcomes": out_stats.get("total_outcomes", 0),
            "successful_outcomes": out_stats.get("successful_outcomes", 0),
            "unsuccessful_outcomes": out_stats.get("unsuccessful_outcomes", 0),
            "total_memory_events": total_memory_events,
        },
        "week_over_week": {
            "current_week_count": curr_w["count"],
            "previous_week_count": prev_w["count"],
            "volume_pct_change": _safe_pct_change(curr_w["count"], prev_w["count"]),
            "current_week_sentiment": round(curr_w.get("avg_sentiment") or 0.0, 3),
            "previous_week_sentiment": round(prev_w.get("avg_sentiment") or 0.0, 3),
            "sentiment_delta": round(
                (curr_w.get("avg_sentiment") or 0.0) - (prev_w.get("avg_sentiment") or 0.0), 3
            ),
            "current_week_negative": curr_w["negative_count"],
            "previous_week_negative": prev_w["negative_count"],
        },
        "sentiment_distribution": [
            {"sentiment": "positive", "count": fb_stats.get("positive_count", 0)},
            {"sentiment": "neutral", "count": fb_stats.get("neutral_count", 0)},
            {"sentiment": "negative", "count": fb_stats.get("negative_count", 0)},
            {"sentiment": "mixed", "count": fb_stats.get("mixed_count", 0)},
        ],
        "top_aspects": top_aspects,
        "sentiment_trend": sentiment_trend,
        "channel_distribution": channel_distribution,
        "releases": releases,
    }


def get_aspect_analytics(days: int = 90, aspect: Optional[str] = None) -> dict[str, Any]:
    """Return detailed per-aspect breakdown, issue categories, and aspect sentiment trend."""
    db = get_db()
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    match_stage: dict[str, Any] = {"created_at": {"$gte": cutoff}}

    aspects_pipeline: list[dict[str, Any]] = [
        {"$match": match_stage},
        {"$unwind": "$aspects"},
    ]
    if aspect:
        aspects_pipeline.append({"$match": {"aspects.aspect_name": aspect}})

    aspects = list(
        db["feedback_items"].aggregate(
            aspects_pipeline
            + [
                {
                    "$group": {
                        "_id": "$aspects.aspect_name",
                        "total_mentions": {"$sum": 1},
                        "positive_count": {
                            "$sum": {
                                "$cond": [{"$eq": ["$aspects.sentiment", "positive"]}, 1, 0]
                            }
                        },
                        "neutral_count": {
                            "$sum": {
                                "$cond": [{"$eq": ["$aspects.sentiment", "neutral"]}, 1, 0]
                            }
                        },
                        "negative_count": {
                            "$sum": {
                                "$cond": [{"$eq": ["$aspects.sentiment", "negative"]}, 1, 0]
                            }
                        },
                        "avg_sentiment_score": {"$avg": "$aspects.sentiment_score"},
                        "bug_count": {
                            "$sum": {
                                "$cond": [{"$eq": ["$aspects.issue_category", "bug"]}, 1, 0]
                            }
                        },
                        "ux_friction_count": {
                            "$sum": {
                                "$cond": [
                                    {"$eq": ["$aspects.issue_category", "ux_friction"]},
                                    1,
                                    0,
                                ]
                            }
                        },
                        "feature_request_count": {
                            "$sum": {
                                "$cond": [
                                    {"$eq": ["$aspects.issue_category", "feature_request"]},
                                    1,
                                    0,
                                ]
                            }
                        },
                        "praise_count": {
                            "$sum": {
                                "$cond": [{"$eq": ["$aspects.issue_category", "praise"]}, 1, 0]
                            }
                        },
                    }
                },
                {
                    "$project": {
                        "_id": 0,
                        "aspect_name": "$_id",
                        "total_mentions": 1,
                        "positive_count": 1,
                        "neutral_count": 1,
                        "negative_count": 1,
                        "avg_sentiment_score": {"$round": ["$avg_sentiment_score", 3]},
                        "bug_count": 1,
                        "ux_friction_count": 1,
                        "feature_request_count": 1,
                        "praise_count": 1,
                    }
                },
                {"$sort": {"total_mentions": -1, "avg_sentiment_score": 1}},
            ]
        )
    )

    categories = list(
        db["feedback_items"].aggregate(
            aspects_pipeline
            + [
                {"$group": {"_id": "$aspects.issue_category", "count": {"$sum": 1}}},
                {"$project": {"_id": 0, "issue_category": "$_id", "count": 1}},
                {"$sort": {"count": -1}},
            ]
        )
    )

    aspect_trend = list(
        db["feedback_items"].aggregate(
            aspects_pipeline
            + [
                {
                    "$group": {
                        "_id": {
                            "week": {"$dateToString": {"format": "%Y-%U", "date": "$created_at"}},
                            "day": {"$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}},
                        },
                        "count": {"$sum": 1},
                        "avg_sentiment": {"$avg": "$aspects.sentiment_score"},
                    }
                },
                {
                    "$group": {
                        "_id": "$_id.week",
                        "label": {"$min": "$_id.day"},
                        "count": {"$sum": "$count"},
                        "avg_sentiment": {"$avg": "$avg_sentiment"},
                    }
                },
                {
                    "$project": {
                        "_id": 0,
                        "period": "$label",
                        "count": 1,
                        "avg_sentiment": {"$round": ["$avg_sentiment", 3]},
                    }
                },
                {"$sort": {"period": 1}},
            ]
        )
    )

    return {
        "days": days,
        "aspect_filter": aspect,
        "aspects": aspects,
        "issue_categories": categories,
        "aspect_trend": aspect_trend,
    }


def build_analytics_summary_text() -> str:
    """Format live MongoDB analytics into a concise text block for LLM prompts."""
    overview = get_overview_analytics(days=90)
    kpis = overview["kpis"]
    aspects = overview["top_aspects"]
    wow = overview["week_over_week"]

    aspect_lines = [
        (
            f"- {a['aspect_name']}: {a['mention_count']} mentions "
            f"(+{a['positive_count']} / ~{a['neutral_count']} / -{a['negative_count']}), "
            f"avg score {a['avg_sentiment_score']:.2f}"
        )
        for a in aspects
    ]
    aspects_text = "\n".join(aspect_lines) if aspect_lines else "No aspect data yet."

    return (
        f"Total Feedback (90d): {kpis['total_feedback']} | Avg Sentiment Score: {kpis['avg_sentiment_score']:.2f}\n"
        f"Week-over-Week: {wow['current_week_count']} this week vs {wow['previous_week_count']} last week "
        f"(sentiment delta: {wow['sentiment_delta']:+.2f})\n"
        f"Decisions Tracked: {kpis['total_decisions']} (Shipped: {kpis['shipped_decisions']}, "
        f"Outcomes Recorded: {kpis['total_outcomes']}, Unsuccessful: {kpis['unsuccessful_outcomes']})\n"
        f"Top Product Aspects:\n{aspects_text}"
    )
