"""Smoke tests for FastAPI app, MongoDB collection config, and /api/health."""

from fastapi.testclient import TestClient

from app.database import CORE_COLLECTIONS
from app.main import app


def test_health_endpoint_returns_valid_structure() -> None:
    """Verify /api/health returns 200 and expected status fields even without .env."""
    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["app"] == "ProductPulse AI"
    assert payload["status"] in {"ok", "degraded"}
    assert "database" in payload
    assert "groq" in payload
    assert "hindsight" in payload


def test_core_collections_defined() -> None:
    """Verify CORE_COLLECTIONS defines all required MongoDB collections."""
    assert set(CORE_COLLECTIONS) == {"feedback_items", "decisions", "memory_events", "releases"}
