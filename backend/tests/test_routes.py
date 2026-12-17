"""Phase 3 tests for API routers, assistant compare, memory explorer, and synthetic data."""

from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient

from app.main import app
from app.seed.synthetic_data import (
    CHANNELS,
    SYNTHETIC_DECISIONS,
    SYNTHETIC_RELEASES,
    build_synthetic_feedback_items,
)


def test_all_expected_routes_registered() -> None:
    """Verify all core API routes exist on the FastAPI app."""
    paths = set(app.openapi()["paths"].keys())
    expected = {
        "/api/health",
        "/api/feedback",
        "/api/feedback/import",
        "/api/feedback/seed",
        "/api/analytics/overview",
        "/api/analytics/aspects",
        "/api/analytics/emerging",
        "/api/decisions",
        "/api/decisions/validate",
        "/api/decisions/{decision_id}",
        "/api/decisions/{decision_id}/impact",
        "/api/decisions/{decision_id}/outcomes",
        "/api/memory/recall",
        "/api/memory/reflect",
        "/api/memory/events",
        "/api/assistant/chat",
        "/api/assistant/compare",
    }
    assert expected.issubset(paths)


def test_synthetic_data_contains_unsuccessful_outcome_for_demo() -> None:
    """Ensure 90-day synthetic dataset has 5 channels, 5 releases, and unsuccessful outcomes."""
    from datetime import datetime, timezone

    items = build_synthetic_feedback_items(now=datetime.now(timezone.utc), count=180)
    outcomes = [d["outcome"] for d in SYNTHETIC_DECISIONS if d["outcome"] is not None]
    assert len(items) == 180
    assert {item["source"] for item in items} == set(CHANNELS)
    assert len(SYNTHETIC_RELEASES) == 5
    assert all(item["is_synthetic"] is True for item in items)
    assert any(o["outcome_status"] == "unsuccessful" for o in outcomes)


def test_assistant_compare_endpoint_memory_on_vs_off() -> None:
    """Verify /api/assistant/compare returns distinct Memory OFF and Memory ON outputs."""
    mock_groq = MagicMock()
    mock_groq.generate_assistant_response.side_effect = [
        "Generic advice without history.",
        "Grounded advice: avoid modal tooltip tours (reverted previously).",
    ]
    mock_hindsight = MagicMock()
    mock_hindsight.recall.return_value = {
        "results": [{"text": "UNSUCCESSFUL APPROACH WARNING: 5-step modal tooltip tour"}],
        "latency_ms": 42,
    }
    mock_hindsight.reflect.return_value = {
        "text": "Modal tooltip tours increased drop-off by 14%.",
        "latency_ms": 85,
    }

    with (
        patch("app.routers.assistant.analytics_service.build_analytics_summary_text", return_value="Total Feedback: 6"),
        patch("app.routers.assistant.GroqService", return_value=mock_groq),
        patch("app.routers.assistant.HindsightService", return_value=mock_hindsight),
    ):
        with TestClient(app) as client:
            resp = client.post(
                "/api/assistant/compare",
                json={"message": "How should we improve onboarding?"},
            )

    assert resp.status_code == 200
    data = resp.json()
    assert data["memory_off"]["answer"] == "Generic advice without history."
    assert "avoid modal tooltip tours" in data["memory_on"]["answer"]
    assert data["memory_on"]["memory_evidence"]["recall_latency_ms"] == 42
    assert len(data["memory_on"]["memory_evidence"]["recalled_items"]) == 1


def test_feedback_import_batch_endpoint() -> None:
    """Verify /api/feedback/import processes a batch and reports imported/failed counts."""
    fake_created = {
        "id": "11111111-1111-1111-1111-111111111111",
        "source": "app_review",
        "customer_segment": "smb",
        "raw_text": "Search is very slow on large workspaces.",
        "overall_sentiment": "negative",
        "sentiment_score": -0.6,
        "summary": "Slow search.",
        "is_synthetic": False,
        "hindsight_retained": True,
        "created_at": "2026-12-16T10:00:00Z",
        "aspects": [],
    }
    with patch(
        "app.routers.feedback.feedback_service.create_feedback",
        side_effect=[fake_created, RuntimeError("Groq timeout")],
    ):
        with TestClient(app) as client:
            resp = client.post(
                "/api/feedback/import",
                json={
                    "items": [
                        {
                            "source": "app_review",
                            "customer_segment": "smb",
                            "raw_text": "Search is very slow on large workspaces.",
                        },
                        {
                            "source": "support_ticket",
                            "customer_segment": "enterprise",
                            "raw_text": "Export button hangs on Chrome.",
                        },
                    ]
                },
            )

    assert resp.status_code == 201
    body = resp.json()
    assert body["imported_count"] == 1
    assert body["failed_count"] == 1
    assert len(body["items"]) == 1
    assert "Row 2:" in body["errors"][0]


def test_decision_validate_endpoint_flags_unsuccessful_history() -> None:
    """Verify /api/decisions/validate returns genuine retrieved failure warnings."""
    mock_result = {
        "has_warning": True,
        "risk_level": "high",
        "warning_summary": "A 5-step modal tooltip tour was reverted after +14% drop-off.",
        "alternative_recommendation": "Use a non-blocking inline checklist.",
        "referenced_decisions": [{"id": "dec-1", "title": "Add 5-Step Modal Tooltip Tour", "status": "reverted"}],
        "unsuccessful_approaches": [{"id": "dec-1", "title": "Add 5-Step Modal Tooltip Tour", "status": "reverted"}],
        "hindsight_reflection": "Modal tours failed previously.",
        "recalled_items": [],
        "recall_latency_ms": 35,
        "reflect_latency_ms": 60,
    }
    with patch("app.routers.decisions.decision_service.validate_proposed_decision", return_value=mock_result):
        with TestClient(app) as client:
            resp = client.post(
                "/api/decisions/validate",
                json={
                    "title": "Launch guided modal tour",
                    "target_aspect": "Onboarding",
                    "proposed_action": "Add 4-step modal tooltip overlay on login.",
                },
            )
    assert resp.status_code == 200
    body = resp.json()
    assert body["has_warning"] is True
    assert body["risk_level"] == "high"
    assert len(body["unsuccessful_approaches"]) == 1


def test_emerging_issues_endpoint_returns_radar_payload() -> None:
    """Verify /api/analytics/emerging delegates to emerging_service cleanly."""
    mock_radar = {
        "recent_days": 14,
        "min_samples": 3,
        "items": [
            {
                "aspect_name": "Mobile Performance",
                "signal": "rapid_increase",
                "severity": "high",
                "growth_rate_pct": 200.0,
            }
        ],
    }
    with patch("app.routers.analytics.emerging_service.detect_emerging_issues", return_value=mock_radar):
        with TestClient(app) as client:
            resp = client.get("/api/analytics/emerging")
    assert resp.status_code == 200
    assert resp.json()["items"][0]["aspect_name"] == "Mobile Performance"


def test_seed_endpoint_requires_admin_token_in_production() -> None:
    """Verify destructive seed reset is blocked in production without ADMIN_SEED_TOKEN."""
    from types import SimpleNamespace

    prod_settings = SimpleNamespace(environment="production", admin_seed_token="")
    with patch("app.routers.feedback.get_settings", return_value=prod_settings):
        with TestClient(app) as client:
            resp = client.post("/api/feedback/seed?force=true")
    assert resp.status_code == 403

    token_settings = SimpleNamespace(environment="production", admin_seed_token="secret-123")
    with patch("app.routers.feedback.get_settings", return_value=token_settings):
        with TestClient(app) as client:
            bad = client.post("/api/feedback/seed", headers={"X-Admin-Token": "wrong"})
    assert bad.status_code == 403
