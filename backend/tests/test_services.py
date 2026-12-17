"""Unit tests for GroqService and HindsightService."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.services.groq_service import GroqService
from app.services.hindsight_service import HindsightService


def _mock_groq_completion(content: str) -> SimpleNamespace:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )


def test_groq_analyze_feedback_parses_valid_json() -> None:
    """GroqService should parse and validate structured ABSA JSON output."""
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_groq_completion(
        """
        {
          "overall_sentiment": "negative",
          "sentiment_score": -0.7,
          "summary": "User experienced checkout failures on mobile.",
          "aspects": [
            {
              "aspect_name": "Checkout Flow",
              "sentiment": "negative",
              "sentiment_score": -0.85,
              "evidence_quote": "payment button froze twice",
              "issue_category": "bug"
            }
          ]
        }
        """
    )

    service = GroqService(client=mock_client, model="openai/gpt-oss-120b")
    result = service.analyze_feedback(
        raw_text="The payment button froze twice during checkout on iOS.",
        source="app_review",
        customer_segment="smb",
    )

    assert result.overall_sentiment == "negative"
    assert result.sentiment_score == pytest.approx(-0.7)
    assert len(result.aspects) == 1
    assert result.aspects[0].aspect_name == "Checkout Flow"
    assert result.aspects[0].issue_category == "bug"


def test_groq_analyze_feedback_retries_once_on_invalid_json() -> None:
    """GroqService should retry once if the first completion is malformed JSON."""
    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = [
        _mock_groq_completion("not valid json"),
        _mock_groq_completion(
            '{"overall_sentiment":"positive","sentiment_score":0.8,"summary":"Fast onboarding.","aspects":[]}'
        ),
    ]

    service = GroqService(client=mock_client)
    result = service.analyze_feedback("Loved the quick setup!", "survey", "free")

    assert result.overall_sentiment == "positive"
    assert mock_client.chat.completions.create.call_count == 2


def test_groq_assistant_memory_on_vs_off_prompts() -> None:
    """Verify Memory ON includes Hindsight context while Memory OFF omits it."""
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_groq_completion("Answer")
    service = GroqService(client=mock_client)

    service.generate_assistant_response(
        message="How do we fix onboarding?",
        analytics_context="Onboarding negative: 14",
        memory_context=None,
    )
    off_messages = mock_client.chat.completions.create.call_args.kwargs["messages"]
    assert "WITHOUT persistent historical memory" in off_messages[0]["content"]

    service.generate_assistant_response(
        message="How do we fix onboarding?",
        analytics_context="Onboarding negative: 14",
        memory_context="Tooltip tour failed previously (+12% drop-off).",
    )
    on_messages = mock_client.chat.completions.create.call_args.kwargs["messages"]
    assert "Hindsight Persistent Memory Context" in on_messages[1]["content"]
    assert "Tooltip tour failed previously" in on_messages[1]["content"]


def test_hindsight_service_retain_recall_reflect() -> None:
    """Verify HindsightService wraps retain, recall, and reflect cleanly."""
    mock_client = MagicMock()
    mock_client.retain.return_value = SimpleNamespace(
        success=True, bank_id="test-bank", items_count=1, operation_id="op-1"
    )
    mock_client.recall.return_value = SimpleNamespace(
        results=[SimpleNamespace(model_dump=lambda mode="json": {"text": "Past bug"})],
        entities=None,
    )
    mock_client.reflect.return_value = SimpleNamespace(
        text="Avoid tooltip tours; simplify form fields instead.",
        based_on=None,
    )

    service = HindsightService(client=mock_client, bank_id="test-bank")

    retain_res = service.retain("Sample memory")
    assert retain_res["success"] is True
    assert retain_res["bank_id"] == "test-bank"

    recall_res = service.recall("onboarding issues")
    assert recall_res["results"] == [{"text": "Past bug"}]

    reflect_res = service.reflect("what should we avoid?")
    assert "Avoid tooltip tours" in reflect_res["text"]


def test_hindsight_outcome_formatter_highlights_unsuccessful() -> None:
    """Unsuccessful outcomes should be explicitly prefixed for high-salience recall."""
    text = HindsightService.format_outcome_memory(
        decision_title="Add 3-step tooltip tour",
        target_aspect="Onboarding",
        outcome_status="unsuccessful",
        impact_summary="Users skipped tooltips and churned.",
        metric_delta="+12% drop-off",
        lessons_learned="Interactive checklists work better than modal tours.",
    )
    assert text.startswith("UNSUCCESSFUL APPROACH WARNING:")
    assert "Interactive checklists work better" in text
