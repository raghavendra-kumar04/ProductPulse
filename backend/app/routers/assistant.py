"""Conversational AI Product Assistant & Memory ON/OFF comparison endpoints."""

from concurrent.futures import ThreadPoolExecutor
import re
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pymongo import DESCENDING

from app.database import get_db
from app.models.schemas import AssistantChatRequest
from app.rate_limit import rate_limit
from app.services import analytics_service
from app.services.groq_service import GroqService
from app.services.hindsight_service import HindsightService

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


def _collect_supporting_records(query: str) -> dict[str, Any]:
    """Find genuine matching decisions, outcomes, and feedback IDs from MongoDB for transparency."""
    try:
        db = get_db()
    except RuntimeError:
        return {
            "referenced_decisions": [],
            "past_outcomes": [],
            "unsuccessful_approaches": [],
            "supporting_feedback_ids": [],
        }

    tokens = [t for t in re.findall(r"[a-zA-Z0-9]{3,}", query.lower()) if t not in {"how", "what", "should", "for", "with", "the", "and", "our", "new", "users"}]
    decisions = list(db["decisions"].find({}, {"_id": 0}).sort("created_at", DESCENDING))

    referenced_decisions: list[dict[str, Any]] = []
    past_outcomes: list[dict[str, Any]] = []
    unsuccessful_approaches: list[dict[str, Any]] = []

    for dec in decisions:
        haystack = f"{dec.get('title', '')} {dec.get('target_aspect', '')} {dec.get('problem_statement', '')}".lower()
        if not tokens or any(tok in haystack for tok in tokens):
            referenced_decisions.append(
                {
                    "id": dec["id"],
                    "title": dec["title"],
                    "target_aspect": dec["target_aspect"],
                    "status": dec["status"],
                }
            )
            for out in dec.get("outcomes") or []:
                out_entry = {
                    "id": out["id"],
                    "decision_id": dec["id"],
                    "decision_title": dec["title"],
                    "outcome_status": out["outcome_status"],
                    "metric_delta": out.get("metric_delta", ""),
                    "lessons_learned": out["lessons_learned"],
                }
                past_outcomes.append(out_entry)
                if out["outcome_status"] == "unsuccessful" or dec["status"] == "reverted":
                    unsuccessful_approaches.append(out_entry)

    fb_query: dict[str, Any] = {}
    if tokens:
        pattern = re.compile("|".join(re.escape(t) for t in tokens[:5]), re.IGNORECASE)
        fb_query["$or"] = [{"raw_text": pattern}, {"aspects.aspect_name": pattern}]

    supporting_fb = list(
        db["feedback_items"]
        .find(fb_query, {"_id": 0, "id": 1})
        .sort("created_at", DESCENDING)
        .limit(8)
    )
    return {
        "referenced_decisions": referenced_decisions[:5],
        "past_outcomes": past_outcomes[:5],
        "unsuccessful_approaches": unsuccessful_approaches[:4],
        "supporting_feedback_ids": [f["id"] for f in supporting_fb],
    }


def _build_memory_context(query: str, hindsight: HindsightService) -> tuple[str, dict[str, Any]]:
    """Run Hindsight recall + reflect concurrently and format retrieved context + raw trace."""
    with ThreadPoolExecutor(max_workers=2) as pool:
        recall_fut = pool.submit(
            hindsight.recall,
            query=query,
            max_tokens=1536,
            budget="low",
            related_entity_type="chat",
        )
        reflect_fut = pool.submit(
            hindsight.reflect,
            query=query,
            budget="low",
            related_entity_type="chat",
        )
        recall_res = recall_fut.result()
        reflect_res = reflect_fut.result()

    recall_items = recall_res.get("results", [])
    recall_lines = []
    for idx, item in enumerate(recall_items[:8], start=1):
        text = item.get("text") or item.get("content") or str(item)
        recall_lines.append(f"{idx}. {text}")

    supporting = _collect_supporting_records(query)
    memory_context = (
        f"Synthesized Reflection:\n{reflect_res.get('text', 'No reflection available.')}\n\n"
        f"Recalled Historical Items:\n" + ("\n".join(recall_lines) if recall_lines else "None found.")
    )
    evidence = {
        "reflection": reflect_res.get("text", ""),
        "recalled_items": recall_items[:8],
        "recall_latency_ms": recall_res.get("latency_ms", 0),
        "reflect_latency_ms": reflect_res.get("latency_ms", 0),
        **supporting,
    }
    return memory_context, evidence


@router.post("/chat")
def assistant_chat(payload: AssistantChatRequest):
    """Answer a product question with Hindsight memory enabled or disabled."""
    try:
        analytics_text = analytics_service.build_analytics_summary_text()
        groq = GroqService()

        evidence = None
        memory_context = None
        if payload.memory_enabled:
            hindsight = HindsightService()
            memory_context, evidence = _build_memory_context(payload.message, hindsight)

        start = time.perf_counter()
        answer = groq.generate_assistant_response(
            message=payload.message,
            analytics_context=analytics_text,
            memory_context=memory_context,
        )
        llm_latency_ms = int((time.perf_counter() - start) * 1000)
        return {
            "memory_enabled": payload.memory_enabled,
            "answer": answer,
            "latency_ms": llm_latency_ms,
            "analytics_context": analytics_text,
            "memory_evidence": evidence,
        }
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/compare", dependencies=[Depends(rate_limit(20, 60))])
def compare_memory_on_off(payload: AssistantChatRequest):
    """Run the exact same prompt with Memory OFF vs Memory ON side-by-side."""
    try:
        analytics_text = analytics_service.build_analytics_summary_text()
        groq = GroqService()
        hindsight = HindsightService()

        # Run Memory OFF LLM call concurrently with Hindsight recall + reflect
        t_start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=3) as pool:
            off_fut = pool.submit(
                groq.generate_assistant_response,
                message=payload.message,
                analytics_context=analytics_text,
                memory_context=None,
            )
            mem_fut = pool.submit(_build_memory_context, payload.message, hindsight)

            answer_off = off_fut.result()
            latency_off_ms = int((time.perf_counter() - t_start) * 1000)

            memory_context, evidence = mem_fut.result()

        t_on_llm = time.perf_counter()
        answer_on = groq.generate_assistant_response(
            message=payload.message,
            analytics_context=analytics_text,
            memory_context=memory_context,
        )
        latency_on_ms = (
            evidence.get("recall_latency_ms", 0)
            + evidence.get("reflect_latency_ms", 0)
            + int((time.perf_counter() - t_on_llm) * 1000)
        )

        return {
            "query": payload.message,
            "analytics_context": analytics_text,
            "memory_off": {
                "answer": answer_off,
                "latency_ms": latency_off_ms,
            },
            "memory_on": {
                "answer": answer_on,
                "latency_ms": latency_on_ms,
                "memory_evidence": evidence,
            },
        }
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
