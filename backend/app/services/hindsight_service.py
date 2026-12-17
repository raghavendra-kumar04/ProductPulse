"""Hindsight Cloud service wrapping retain, recall, and reflect with trace logging."""

from datetime import datetime, timezone
import logging
import threading
import time
from typing import Any, Optional
from uuid import UUID, uuid4

from hindsight_client import Hindsight

from app.config import get_settings
from app.database import get_db
from app.models.schemas import MemoryOperation

logger = logging.getLogger(__name__)

_THREAD_LOCAL = threading.local()
_CREATED_CLIENTS_LOCK = threading.Lock()
_CREATED_CLIENTS: list[Hindsight] = []


def close_hindsight_clients() -> None:
    """Close all cached Hindsight clients cleanly on application shutdown."""
    with _CREATED_CLIENTS_LOCK:
        clients = list(_CREATED_CLIENTS)
        _CREATED_CLIENTS.clear()
    for client in clients:
        try:
            client.close()
        except Exception:
            pass


def _to_serializable(obj: Any) -> Any:
    """Convert Pydantic/SDK objects into JSON-serializable dicts/lists."""
    if obj is None:
        return None
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    if isinstance(obj, list):
        return [_to_serializable(item) for item in obj]
    if isinstance(obj, dict):
        return {k: _to_serializable(v) for k, v in obj.items()}
    return obj


class HindsightService:
    """Central persistent memory service powered by Hindsight Cloud."""

    def __init__(
        self,
        client: Optional[Hindsight] = None,
        bank_id: Optional[str] = None,
    ) -> None:
        settings = get_settings()
        self._api_key = settings.hindsight_api_key
        self._base_url = settings.hindsight_base_url
        self._bank_id = bank_id or settings.hindsight_bank_id
        self._client = client

    def _get_client(self) -> Hindsight:
        if self._client is not None:
            return self._client
        if not self._api_key:
            raise RuntimeError("HINDSIGHT_API_KEY is not configured.")
        cache = getattr(_THREAD_LOCAL, "clients", None)
        if cache is None:
            cache = {}
            _THREAD_LOCAL.clients = cache
        cache_key = (self._base_url, self._api_key)
        if cache_key not in cache:
            created = Hindsight(base_url=self._base_url, api_key=self._api_key)
            cache[cache_key] = created
            with _CREATED_CLIENTS_LOCK:
                _CREATED_CLIENTS.append(created)
        return cache[cache_key]

    def _log_memory_event(
        self,
        operation: MemoryOperation,
        query_or_summary: str,
        latency_ms: int,
        related_entity_type: str = "general",
        related_entity_id: Optional[UUID] = None,
    ) -> None:
        """Persist a memory trace event to MongoDB for the Memory Explorer."""
        try:
            db = get_db()
            db["memory_events"].insert_one(
                {
                    "id": str(uuid4()),
                    "operation": operation,
                    "bank_id": self._bank_id,
                    "query_or_summary": query_or_summary[:500],
                    "related_entity_type": related_entity_type,
                    "related_entity_id": str(related_entity_id) if related_entity_id else None,
                    "latency_ms": latency_ms,
                    "created_at": datetime.now(timezone.utc),
                }
            )
        except RuntimeError:
            # MongoDB client not initialized (e.g. unit test without DB).
            pass
        except Exception:
            logger.warning("Failed to log memory_event for %s", operation, exc_info=True)

    def _with_retry(self, fn):
        """Execute a Hindsight SDK call with bounded 2-attempt retry on transient errors."""
        last_exc: Optional[Exception] = None
        for attempt in range(2):
            try:
                return fn()
            except Exception as exc:
                last_exc = exc
                if attempt == 0:
                    time.sleep(0.5)
        raise last_exc  # type: ignore[misc]

    def retain(
        self,
        content: str,
        context: Optional[str] = None,
        tags: Optional[list[str]] = None,
        metadata: Optional[dict[str, str]] = None,
        document_id: Optional[str] = None,
        retain_async: bool = False,
        related_entity_type: str = "general",
        related_entity_id: Optional[UUID] = None,
    ) -> dict[str, Any]:
        """Store an experience, feedback, decision, or outcome in Hindsight."""
        client = self._get_client()
        start = time.perf_counter()
        response = self._with_retry(
            lambda: client.retain(
                bank_id=self._bank_id,
                content=content,
                context=context,
                tags=tags,
                metadata=metadata,
                document_id=document_id,
                retain_async=retain_async,
            )
        )
        latency_ms = int((time.perf_counter() - start) * 1000)

        self._log_memory_event(
            operation="retain",
            query_or_summary=content[:200],
            latency_ms=latency_ms,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
        )
        success = bool(getattr(response, "success", True))
        memory_status = (
            "processing" if (success and retain_async) else ("available" if success else "failed")
        )
        return {
            "success": success,
            "memory_status": memory_status,
            "bank_id": getattr(response, "bank_id", self._bank_id),
            "items_count": getattr(response, "items_count", 1),
            "operation_id": getattr(response, "operation_id", None),
            "latency_ms": latency_ms,
        }

    def recall(
        self,
        query: str,
        max_tokens: int = 1536,
        budget: str = "low",
        tags: Optional[list[str]] = None,
        related_entity_type: str = "query",
        related_entity_id: Optional[UUID] = None,
    ) -> dict[str, Any]:
        """Retrieve relevant historical memories via Hindsight's multi-strategy recall."""
        client = self._get_client()
        start = time.perf_counter()
        response = self._with_retry(
            lambda: client.recall(
                bank_id=self._bank_id,
                query=query,
                max_tokens=max_tokens,
                budget=budget,
                tags=tags,
                include_entities=True,
            )
        )
        latency_ms = int((time.perf_counter() - start) * 1000)

        self._log_memory_event(
            operation="recall",
            query_or_summary=query,
            latency_ms=latency_ms,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
        )
        raw_results = getattr(response, "results", []) or []
        return {
            "bank_id": self._bank_id,
            "query": query,
            "results": _to_serializable(raw_results),
            "entities": _to_serializable(getattr(response, "entities", None)),
            "latency_ms": latency_ms,
        }

    def reflect(
        self,
        query: str,
        context: Optional[str] = None,
        budget: str = "low",
        tags: Optional[list[str]] = None,
        related_entity_type: str = "query",
        related_entity_id: Optional[UUID] = None,
    ) -> dict[str, Any]:
        """Synthesize disposition-aware insights across historical memories."""
        client = self._get_client()
        start = time.perf_counter()
        response = self._with_retry(
            lambda: client.reflect(
                bank_id=self._bank_id,
                query=query,
                context=context,
                budget=budget,
                tags=tags,
                include_facts=True,
            )
        )
        latency_ms = int((time.perf_counter() - start) * 1000)

        self._log_memory_event(
            operation="reflect",
            query_or_summary=query,
            latency_ms=latency_ms,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
        )
        return {
            "bank_id": self._bank_id,
            "query": query,
            "text": getattr(response, "text", "") or "",
            "based_on": _to_serializable(getattr(response, "based_on", None)),
            "latency_ms": latency_ms,
        }

    @staticmethod
    def format_feedback_memory(
        source: str,
        customer_segment: str,
        overall_sentiment: str,
        summary: str,
        aspects: list[dict[str, Any]],
    ) -> str:
        """Format analyzed customer feedback into a rich episodic memory entry."""
        aspect_lines = [
            f"- {a['aspect_name']} ({a['sentiment']}, {a['issue_category']}): \"{a.get('evidence_quote', '')}\""
            for a in aspects
        ]
        aspects_block = "\n".join(aspect_lines) if aspect_lines else "- General product feedback"
        return (
            f"Customer Feedback [{source} | segment: {customer_segment} | overall sentiment: {overall_sentiment}]\n"
            f"Summary: {summary}\n"
            f"Identified Product Aspects:\n{aspects_block}"
        )

    @staticmethod
    def format_decision_memory(
        title: str,
        target_aspect: str,
        problem_statement: str,
        proposed_action: str,
        rationale: str,
        status: str,
    ) -> str:
        """Format a product decision into a structured memory entry."""
        return (
            f"Product Decision [{status}] targeting aspect '{target_aspect}': {title}\n"
            f"Problem: {problem_statement}\n"
            f"Action Taken/Proposed: {proposed_action}\n"
            f"Rationale: {rationale or 'N/A'}"
        )

    @staticmethod
    def format_outcome_memory(
        decision_title: str,
        target_aspect: str,
        outcome_status: str,
        impact_summary: str,
        metric_delta: str,
        lessons_learned: str,
    ) -> str:
        """Format a decision outcome so Hindsight learns what worked and what failed."""
        warning_prefix = (
            "UNSUCCESSFUL APPROACH WARNING: " if outcome_status == "unsuccessful" else ""
        )
        return (
            f"{warning_prefix}Outcome for Decision '{decision_title}' (aspect: {target_aspect}): "
            f"Status={outcome_status}\n"
            f"Impact: {impact_summary}\n"
            f"Metric Delta: {metric_delta or 'N/A'}\n"
            f"Lessons Learned: {lessons_learned}"
        )
