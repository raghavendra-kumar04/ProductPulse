"""Clearly labeled 90-day historical synthetic dataset seeder for ProductPulse AI."""

from datetime import datetime, timedelta, timezone
import logging
import random
from typing import Any, Optional
from uuid import NAMESPACE_DNS, uuid5

from app.database import get_db
from app.services.hindsight_service import HindsightService

logger = logging.getLogger(__name__)

CHANNELS = ["support_ticket", "app_review", "sales_call", "survey", "community_forum"]
SEGMENTS = ["enterprise", "smb", "free"]

SYNTHETIC_RELEASES = [
    {
        "version": "v2.1.0",
        "title": "Onboarding 5-Step Modal Tooltip Tour",
        "days_ago": 65,
        "target_aspect": "Onboarding",
        "summary": "Introduced a mandatory 5-step modal tooltip walkthrough on first workspace login.",
    },
    {
        "version": "v2.2.0",
        "title": "Inline Onboarding Checklist (Reverted Modal Tour)",
        "days_ago": 45,
        "target_aspect": "Onboarding",
        "summary": "Reverted modal tooltip tour and replaced it with a non-blocking inline checklist and sample workspace.",
    },
    {
        "version": "v2.3.0",
        "title": "Express Apple Pay & Persistent Checkout",
        "days_ago": 35,
        "target_aspect": "Checkout Flow",
        "summary": "Added one-click Apple Pay / Google Pay express checkout and persistent cart state.",
    },
    {
        "version": "v2.4.0",
        "title": "Flexible Per-Seat Add-on Tier",
        "days_ago": 22,
        "target_aspect": "Pricing",
        "summary": "Enabled $12/seat add-ons on Starter tier up to 8 seats.",
    },
    {
        "version": "v2.5.0",
        "title": "Mobile Analytics v2 Charts Update",
        "days_ago": 7,
        "target_aspect": "Mobile Performance",
        "summary": "Shipped new interactive charts to Android & iOS mobile tabs.",
    },
]

SYNTHETIC_DECISIONS = [
    {
        "key": "dec-onboarding-modal",
        "title": "Add 5-Step Modal Tooltip Tour for New Workspaces",
        "target_aspect": "Onboarding",
        "release_version": "v2.1.0",
        "days_ago": 66,
        "problem_statement": "New SMB signups were dropping off before creating their first project.",
        "proposed_action": "Launch a mandatory 5-step modal tooltip walkthrough on first login.",
        "rationale": "Assumed guided modals would clarify key features faster.",
        "status": "reverted",
        "ai_recommended": False,
        "outcome": {
            "outcome_status": "unsuccessful",
            "impact_summary": "Users immediately dismissed or got stuck in the modal overlay, increasing Day-1 drop-off and negative Onboarding tickets.",
            "metric_delta": "+14% onboarding drop-off",
            "lessons_learned": "Never use blocking multi-step modal tours; use a non-blocking inline checklist with pre-populated sample data instead.",
        },
    },
    {
        "key": "dec-onboarding-checklist",
        "title": "Replace Modal Tour with Non-Blocking Inline Checklist",
        "target_aspect": "Onboarding",
        "release_version": "v2.2.0",
        "days_ago": 46,
        "problem_statement": "v2.1.0 modal tour caused a spike in negative Onboarding sentiment and support tickets.",
        "proposed_action": "Revert modal tour and ship a dismissible inline checklist with sample data.",
        "rationale": "Let users explore the workspace unobstructed while showing clear next steps.",
        "status": "shipped",
        "ai_recommended": True,
        "outcome": {
            "outcome_status": "successful",
            "impact_summary": "Onboarding completion recovered and positive sentiment rebounded across SMB and Free segments.",
            "metric_delta": "-22% onboarding drop-off",
            "lessons_learned": "Non-blocking inline checklists with sample data outperform modal walkthroughs.",
        },
    },
    {
        "key": "dec-checkout-apple-pay",
        "title": "Enable One-Click Apple Pay & Persistent Cart",
        "target_aspect": "Checkout Flow",
        "release_version": "v2.3.0",
        "days_ago": 36,
        "problem_statement": "High cart abandonment during SMB self-serve plan upgrades.",
        "proposed_action": "Integrate Apple Pay / Google Pay express checkout and persist billing state across refreshes.",
        "rationale": "Reduce card-entry friction on mobile and desktop.",
        "status": "shipped",
        "ai_recommended": True,
        "outcome": {
            "outcome_status": "successful",
            "impact_summary": "Express checkout cut upgrade time under 15 seconds and reduced abandonment.",
            "metric_delta": "-28% checkout abandonment",
            "lessons_learned": "Express wallet options directly lift SMB self-serve conversion.",
        },
    },
    {
        "key": "dec-pricing-per-seat",
        "title": "Introduce Per-Seat Add-on Between Starter and Growth",
        "target_aspect": "Pricing",
        "release_version": "v2.4.0",
        "days_ago": 23,
        "problem_statement": "Small teams churned when forced to upgrade to a 20-seat bundle for 1-3 extra users.",
        "proposed_action": "Allow flexible $12/seat add-ons on Starter tier up to 8 seats.",
        "rationale": "Bridge the pricing cliff without cannibalizing Growth features.",
        "status": "shipped",
        "ai_recommended": True,
        "outcome": {
            "outcome_status": "partially_successful",
            "impact_summary": "Reduced SMB seat-upgrade complaints, though some users still find Growth tier gating confusing.",
            "metric_delta": "-15% pricing churn",
            "lessons_learned": "Flexible seat add-ons help SMBs, but clearer tier comparison copy is still needed.",
        },
    },
    {
        "key": "dec-search-sku",
        "title": "Partial SKU Tokenization & Streaming CSV Export",
        "target_aspect": "Search",
        "release_version": None,
        "days_ago": 5,
        "problem_statement": "Enterprise users report partial SKU search misses and CSV export timeouts above 5,000 rows.",
        "proposed_action": "Add n-gram SKU indexing and async streaming CSV export.",
        "rationale": "Unblock enterprise ticket workflows without full search re-architecture.",
        "status": "in_progress",
        "ai_recommended": True,
        "outcome": None,
    },
]

# Aspect templates for generating realistic 90-day feedback items
_TEMPLATES: list[dict[str, Any]] = [
    # Onboarding - pre-v2.1.0 & v2.1.0 negative
    {
        "aspect": "Onboarding",
        "window": (-90, -66),
        "sentiment": "negative",
        "score": -0.35,
        "category": "ux_friction",
        "text": "Initial workspace setup took too long—we weren't sure which project template to pick first.",
        "quote": "Initial workspace setup took too long",
        "summary": "User experienced mild friction choosing an initial workspace template.",
    },
    {
        "aspect": "Onboarding",
        "window": (-65, -46),
        "sentiment": "negative",
        "score": -0.82,
        "category": "ux_friction",
        "text": "Got completely stuck on the 5-step modal tooltip tour. The overlay blocked the save button and wouldn't dismiss cleanly.",
        "quote": "stuck on the 5-step modal tooltip tour",
        "summary": "User blocked by mandatory 5-step modal tooltip tour introduced in v2.1.0.",
    },
    {
        "aspect": "Onboarding",
        "window": (-45, 0),
        "sentiment": "positive",
        "score": 0.72,
        "category": "praise",
        "text": "The new inline onboarding checklist with pre-loaded sample data got our team running in under 5 minutes!",
        "quote": "inline onboarding checklist with pre-loaded sample data",
        "summary": "User praised the v2.2.0 non-blocking inline onboarding checklist.",
    },
    # Checkout Flow
    {
        "aspect": "Checkout Flow",
        "window": (-90, -36),
        "sentiment": "negative",
        "score": -0.62,
        "category": "ux_friction",
        "text": "Card form reset twice when switching billing cycles during checkout, causing our admin to abandon the upgrade.",
        "quote": "Card form reset twice when switching billing cycles",
        "summary": "Checkout state loss caused upgrade abandonment.",
    },
    {
        "aspect": "Checkout Flow",
        "window": (-35, 0),
        "sentiment": "positive",
        "score": 0.86,
        "category": "praise",
        "text": "One-click Apple Pay in checkout was a lifesaver—renewal took 10 seconds instead of hunting for a corporate card.",
        "quote": "One-click Apple Pay in checkout was a lifesaver",
        "summary": "Customer praised fast Apple Pay express checkout from v2.3.0.",
    },
    # Pricing
    {
        "aspect": "Pricing",
        "window": (-90, -23),
        "sentiment": "negative",
        "score": -0.66,
        "category": "ux_friction",
        "text": "Pricing jump between Starter and Growth is too steep—we only need 2 extra seats, not 20.",
        "quote": "Pricing jump between Starter and Growth is too steep",
        "summary": "SMB customer frustrated by rigid seat-tier jump.",
    },
    {
        "aspect": "Pricing",
        "window": (-22, 0),
        "sentiment": "positive",
        "score": 0.48,
        "category": "praise",
        "text": "Adding 2 flexible seats on Starter without jumping to Growth saved us a lot of budget this quarter.",
        "quote": "Adding 2 flexible seats on Starter",
        "summary": "Customer appreciated the v2.4.0 per-seat add-on option.",
    },
    # Mobile Performance (recent spike after v2.5.0 at day -7!)
    {
        "aspect": "Mobile Performance",
        "window": (-90, -8),
        "sentiment": "neutral",
        "score": -0.05,
        "category": "ux_friction",
        "text": "Mobile app works fine for quick checks, though chart tooltips are slightly cramped on smaller screens.",
        "quote": "chart tooltips are slightly cramped on smaller screens",
        "summary": "Minor mobile layout feedback prior to v2.5.0.",
    },
    {
        "aspect": "Mobile Performance",
        "window": (-7, 0),
        "sentiment": "negative",
        "score": -0.84,
        "category": "bug",
        "text": "Since the v2.5.0 mobile update, the Android analytics tab takes 7+ seconds to load and freezes when scrolling.",
        "quote": "Android analytics tab takes 7+ seconds to load and freezes",
        "summary": "Severe Android performance regression reported after v2.5.0.",
    },
    # Integrations (steady enterprise demand)
    {
        "aspect": "Integrations",
        "window": (-90, 0),
        "sentiment": "negative",
        "score": -0.46,
        "category": "feature_request",
        "text": "Security team approved the pilot, but we need SAML SSO with Okta and granular audit logs before rolling out to 400 seats.",
        "quote": "need SAML SSO with Okta and granular audit logs",
        "summary": "Enterprise rollout blocked on Okta SSO and audit logs.",
    },
    # Search & Data Export (growing enterprise friction in last 14 days)
    {
        "aspect": "Search",
        "window": (-30, 0),
        "sentiment": "negative",
        "score": -0.71,
        "category": "bug",
        "text": "Search results for historical tickets don't match partial SKU codes, making root-cause lookups slow.",
        "quote": "don't match partial SKU codes",
        "summary": "Partial SKU search misses reported in ticket lookup.",
    },
    {
        "aspect": "Data Export",
        "window": (-21, 0),
        "sentiment": "negative",
        "score": -0.68,
        "category": "bug",
        "text": "Exporting filtered feedback to CSV times out whenever the result set exceeds 5,000 rows.",
        "quote": "CSV times out whenever the result set exceeds 5,000 rows",
        "summary": "CSV export timeout on large filtered datasets.",
    },
    # Dashboard UI (steady praise)
    {
        "aspect": "Dashboard UI",
        "window": (-90, 0),
        "sentiment": "positive",
        "score": 0.78,
        "category": "praise",
        "text": "The clean layout and aspect sentiment badges make weekly product triage effortless for our PMs.",
        "quote": "clean layout and aspect sentiment badges",
        "summary": "Positive feedback on Dashboard UI clarity.",
    },
]


def _det_uuid(key: str) -> str:
    return str(uuid5(NAMESPACE_DNS, f"productpulse.synthetic.{key}"))


def build_synthetic_feedback_items(now: datetime, count: int = 180) -> list[dict[str, Any]]:
    """Deterministically generate ~180 realistic feedback records spanning 90 days."""
    rng = random.Random(42)
    items: list[dict[str, Any]] = []

    for idx in range(count):
        # Bias slightly more recent items in the last 14 days so emerging trends are clear
        if idx < 45:
            days_ago = rng.randint(0, 7)
        elif idx < 85:
            days_ago = rng.randint(8, 25)
        else:
            days_ago = rng.randint(26, 89)

        day_offset = -days_ago
        eligible = [t for t in _TEMPLATES if t["window"][0] <= day_offset <= t["window"][1]]
        tpl = rng.choice(eligible)

        # Ensure Mobile Performance spike in last 7 days is prominent
        if idx < 16 and days_ago <= 7:
            tpl = next(t for t in _TEMPLATES if t["aspect"] == "Mobile Performance" and t["window"][0] == -7)

        channel = CHANNELS[idx % len(CHANNELS)]
        segment = SEGMENTS[idx % len(SEGMENTS)]
        if tpl["aspect"] in {"Integrations", "Search", "Data Export"}:
            segment = "enterprise" if idx % 3 != 0 else "smb"

        jitter = rng.uniform(-0.08, 0.08)
        score = max(-1.0, min(1.0, round(tpl["score"] + jitter, 2)))
        fb_id = _det_uuid(f"fb-{idx}")
        created_at = now - timedelta(days=days_ago, hours=rng.randint(0, 23), minutes=rng.randint(0, 59))

        items.append(
            {
                "id": fb_id,
                "source": channel,
                "customer_segment": segment,
                "raw_text": f"{tpl['text']} [Ref #{idx + 1001}]",
                "overall_sentiment": tpl["sentiment"],
                "sentiment_score": score,
                "summary": tpl["summary"],
                "is_synthetic": True,
                "hindsight_retained": False,
                "created_at": created_at,
                "aspects": [
                    {
                        "id": _det_uuid(f"fb-{idx}-asp-0"),
                        "feedback_id": fb_id,
                        "aspect_name": tpl["aspect"],
                        "sentiment": tpl["sentiment"],
                        "sentiment_score": score,
                        "evidence_quote": tpl["quote"],
                        "issue_category": tpl["category"],
                    }
                ],
            }
        )

    return items


def seed_synthetic_data(
    hindsight_service: Optional[HindsightService] = None,
    force: bool = False,
) -> dict[str, Any]:
    """Insert 90-day synthetic feedback, releases, decisions, and outcomes, and retain in Hindsight."""
    hindsight = hindsight_service or HindsightService()
    db = get_db()

    existing = db["feedback_items"].count_documents({"is_synthetic": True})
    if existing > 0 and not force:
        return {
            "seeded": False,
            "message": f"Synthetic demo dataset already loaded ({existing} items).",
            "feedback_count": existing,
        }

    if force:
        db["feedback_items"].delete_many({"is_synthetic": True})
        db["decisions"].delete_many({"is_synthetic": True})
        db["releases"].delete_many({"is_synthetic": True})

    now = datetime.now(timezone.utc)

    # 1. Insert Releases
    release_docs = [
        {
            "id": _det_uuid(f"release-{rel['version']}"),
            "version": rel["version"],
            "title": rel["title"],
            "target_aspect": rel["target_aspect"],
            "summary": rel["summary"],
            "release_date": now - timedelta(days=rel["days_ago"]),
            "is_synthetic": True,
        }
        for rel in SYNTHETIC_RELEASES
    ]
    db["releases"].insert_many(release_docs)

    # 2. Insert ~180 Feedback Items spanning 90 days across 5 channels
    feedback_docs = build_synthetic_feedback_items(now=now, count=180)
    db["feedback_items"].insert_many(feedback_docs)

    # 3. Retain consolidated 90-day aspect episodes in Hindsight (preserves releases, channels & IDs)
    retained_count = 0
    retained_fb_ids: list[str] = []
    by_aspect: dict[str, list[dict[str, Any]]] = {}
    for fb in feedback_docs:
        asp_name = fb["aspects"][0]["aspect_name"]
        by_aspect.setdefault(asp_name, []).append(fb)

    releases_by_aspect: dict[str, list[str]] = {}
    for rel in SYNTHETIC_RELEASES:
        releases_by_aspect.setdefault(rel["target_aspect"], []).append(
            f"{rel['version']} ({rel['title']})"
        )

    decisions_by_aspect: dict[str, list[str]] = {}
    for dec in SYNTHETIC_DECISIONS:
        outcome_txt = (
            f" -> Outcome: {dec['outcome']['outcome_status']} ({dec['outcome']['metric_delta']})"
            if dec["outcome"]
            else f" -> Status: {dec['status']}"
        )
        decisions_by_aspect.setdefault(dec["target_aspect"], []).append(
            f"{dec['title']}{outcome_txt}"
        )

    for asp_name, group in by_aspect.items():
        pos_cnt = sum(1 for g in group if g["overall_sentiment"] == "positive")
        neu_cnt = sum(1 for g in group if g["overall_sentiment"] == "neutral")
        neg_cnt = sum(1 for g in group if g["overall_sentiment"] == "negative")
        avg_sc = sum(g["sentiment_score"] for g in group) / len(group)
        channels = sorted({g["source"] for g in group})
        sample_ids = [g["id"] for g in group[:8]]
        start_day = min(g["created_at"] for g in group).strftime("%Y-%m-%d")
        end_day = max(g["created_at"] for g in group).strftime("%Y-%m-%d")
        rel_list = ", ".join(releases_by_aspect.get(asp_name, ["None"]))
        dec_list = "; ".join(decisions_by_aspect.get(asp_name, ["None recorded"]))

        consolidated_text = (
            f"Consolidated 90-Day Feedback Summary for Aspect '{asp_name}' ({start_day} to {end_day}):\n"
            f"Total Feedback: {len(group)} | Sentiment Distribution: +{pos_cnt} / ~{neu_cnt} / -{neg_cnt} "
            f"(avg score {avg_sc:+.2f})\n"
            f"Affected Channels: {', '.join(channels)}\n"
            f"Related Releases: {rel_list}\n"
            f"Related Decisions & Outcomes: {dec_list}\n"
            f"Supporting Feedback IDs: {', '.join(sample_ids)}"
        )
        slug = asp_name.lower().replace(" ", "-")
        try:
            hindsight.retain(
                content=consolidated_text,
                context=f"Consolidated 90-day episode for {asp_name}",
                tags=["feedback", "consolidated", "synthetic", asp_name],
                document_id=f"aspect-summary-{slug}",
                retain_async=True,
                related_entity_type="aspect_summary",
            )
            retained_fb_ids.extend(g["id"] for g in group)
            retained_count += 1
        except Exception:
            logger.warning("Hindsight retain skipped during seed for aspect %s", asp_name)

    if retained_fb_ids:
        db["feedback_items"].update_many(
            {"id": {"$in": retained_fb_ids}},
            {"$set": {"hindsight_retained": True, "memory_status": "processing"}},
        )

    # 4. Insert Decisions & Outcomes
    inserted_decisions = 0
    for dec in SYNTHETIC_DECISIONS:
        dec_id = _det_uuid(dec["key"])
        created_at = now - timedelta(days=dec["days_ago"])
        outcomes_list: list[dict[str, Any]] = []
        out_id: Optional[str] = None

        if dec["outcome"]:
            out = dec["outcome"]
            out_id = _det_uuid(f"{dec['key']}-outcome")
            outcomes_list.append(
                {
                    "id": out_id,
                    "decision_id": dec_id,
                    "outcome_status": out["outcome_status"],
                    "impact_summary": out["impact_summary"],
                    "metric_delta": out["metric_delta"],
                    "lessons_learned": out["lessons_learned"],
                    "hindsight_retained": False,
                    "recorded_at": created_at + timedelta(days=10),
                }
            )

        dec_doc = {
            "id": dec_id,
            "title": dec["title"],
            "target_aspect": dec["target_aspect"],
            "release_version": dec["release_version"],
            "release_date": created_at + timedelta(days=1) if dec["release_version"] else None,
            "problem_statement": dec["problem_statement"],
            "proposed_action": dec["proposed_action"],
            "rationale": dec["rationale"],
            "status": dec["status"],
            "ai_recommended": dec["ai_recommended"],
            "is_synthetic": True,
            "created_at": created_at,
            "updated_at": created_at,
            "outcomes": outcomes_list,
        }
        db["decisions"].insert_one(dec_doc)
        inserted_decisions += 1

        try:
            dec_mem = HindsightService.format_decision_memory(
                title=dec["title"],
                target_aspect=dec["target_aspect"],
                problem_statement=dec["problem_statement"],
                proposed_action=dec["proposed_action"],
                rationale=dec["rationale"],
                status=dec["status"],
            )
            hindsight.retain(
                content=dec_mem,
                context=f"Synthetic demo decision ({dec['target_aspect']})",
                tags=["decision", "synthetic", dec["target_aspect"]],
                document_id=f"decision-{dec_id}",
                retain_async=True,
                related_entity_type="decision",
                related_entity_id=dec_id,
            )
            retained_count += 1
        except Exception:
            logger.warning("Hindsight retain skipped during seed for decision %s", dec_id)

        if dec["outcome"] and out_id is not None:
            out = dec["outcome"]
            try:
                out_mem = HindsightService.format_outcome_memory(
                    decision_title=dec["title"],
                    target_aspect=dec["target_aspect"],
                    outcome_status=out["outcome_status"],
                    impact_summary=out["impact_summary"],
                    metric_delta=out["metric_delta"],
                    lessons_learned=out["lessons_learned"],
                )
                hindsight.retain(
                    content=out_mem,
                    context=f"Synthetic demo outcome ({out['outcome_status']})",
                    tags=["outcome", "synthetic", out["outcome_status"], dec["target_aspect"]],
                    document_id=f"outcome-{out_id}",
                    retain_async=True,
                    related_entity_type="outcome",
                    related_entity_id=out_id,
                )
                db["decisions"].update_one(
                    {"id": dec_id, "outcomes.id": out_id},
                    {"$set": {"outcomes.$.hindsight_retained": True}},
                )
                retained_count += 1
            except Exception:
                logger.warning("Hindsight retain skipped during seed for outcome %s", out_id)

    return {
        "seeded": True,
        "message": f"Loaded {len(feedback_docs)} synthetic feedback items across 90 days, {len(release_docs)} releases, and {inserted_decisions} decisions.",
        "feedback_count": len(feedback_docs),
        "releases_count": len(release_docs),
        "decisions_count": inserted_decisions,
        "hindsight_retained_count": retained_count,
    }
