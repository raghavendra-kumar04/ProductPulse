"""Pydantic request and response schemas for ProductPulse AI."""

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field


SentimentLabel = Literal["positive", "neutral", "negative", "mixed"]
AspectSentimentLabel = Literal["positive", "neutral", "negative"]
IssueCategory = Literal["bug", "ux_friction", "feature_request", "praise"]
DecisionStatus = Literal["proposed", "in_progress", "shipped", "reverted"]
OutcomeStatus = Literal["successful", "partially_successful", "unsuccessful"]
MemoryOperation = Literal["retain", "recall", "reflect"]
MemoryStatus = Literal["not_requested", "requested", "processing", "available", "failed"]


class ServiceStatus(BaseModel):
    status: str
    detail: str


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    app: str
    version: str
    environment: str
    database: ServiceStatus
    groq: ServiceStatus
    hindsight: ServiceStatus


class FeedbackCreate(BaseModel):
    source: str = Field(..., min_length=1, max_length=64, examples=["support_ticket"])
    customer_segment: str = Field(..., min_length=1, max_length=64, examples=["enterprise"])
    raw_text: str = Field(..., min_length=5, max_length=5000)
    is_synthetic: bool = False


class FeedbackImportRequest(BaseModel):
    items: list[FeedbackCreate] = Field(..., min_length=1, max_length=50)


class FeedbackImportResponse(BaseModel):
    imported_count: int
    failed_count: int
    items: list["FeedbackOut"] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class FeedbackAspectOut(BaseModel):
    id: UUID
    feedback_id: UUID
    aspect_name: str
    sentiment: AspectSentimentLabel
    sentiment_score: float = Field(..., ge=-1.0, le=1.0)
    evidence_quote: str
    issue_category: IssueCategory


class FeedbackOut(BaseModel):
    id: UUID
    source: str
    customer_segment: str
    raw_text: str
    overall_sentiment: SentimentLabel
    sentiment_score: float = Field(..., ge=-1.0, le=1.0)
    summary: str
    is_synthetic: bool
    hindsight_retained: bool
    memory_status: MemoryStatus = "not_requested"
    created_at: datetime
    aspects: list[FeedbackAspectOut] = Field(default_factory=list)


class DecisionCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    target_aspect: str = Field(..., min_length=2, max_length=100)
    problem_statement: str = Field(..., min_length=5, max_length=2000)
    proposed_action: str = Field(..., min_length=5, max_length=2000)
    rationale: str = Field(default="", max_length=2000)
    release_version: Optional[str] = Field(default=None, max_length=64)
    release_date: Optional[datetime] = None
    override_warning: bool = False
    ai_recommended: bool = False
    is_synthetic: bool = False


class DecisionValidateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    target_aspect: str = Field(..., min_length=2, max_length=100)
    problem_statement: str = Field(default="", max_length=2000)
    proposed_action: str = Field(..., min_length=5, max_length=2000)


class DecisionStatusUpdate(BaseModel):
    status: DecisionStatus


class OutcomeCreate(BaseModel):
    outcome_status: OutcomeStatus
    impact_summary: str = Field(..., min_length=5, max_length=2000)
    metric_delta: str = Field(default="", max_length=200)
    lessons_learned: str = Field(..., min_length=5, max_length=2000)


class OutcomeOut(BaseModel):
    id: UUID
    decision_id: UUID
    outcome_status: OutcomeStatus
    impact_summary: str
    metric_delta: str
    lessons_learned: str
    hindsight_retained: bool
    memory_status: MemoryStatus = "not_requested"
    recorded_at: datetime


class DecisionOut(BaseModel):
    id: UUID
    title: str
    target_aspect: str
    problem_statement: str
    proposed_action: str
    rationale: str
    release_version: Optional[str] = None
    release_date: Optional[datetime] = None
    override_warning: bool = False
    status: DecisionStatus
    ai_recommended: bool
    is_synthetic: bool
    created_at: datetime
    updated_at: datetime
    outcomes: list[OutcomeOut] = Field(default_factory=list)


class MemoryQueryRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1000)


class MemoryEventOut(BaseModel):
    id: UUID
    operation: MemoryOperation
    bank_id: str
    query_or_summary: str
    related_entity_type: str
    related_entity_id: Optional[UUID] = None
    latency_ms: int
    created_at: datetime


class AssistantChatRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=2000)
    memory_enabled: bool = True
