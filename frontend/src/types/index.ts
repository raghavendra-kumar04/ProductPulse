export type SentimentLabel = "positive" | "neutral" | "negative" | "mixed";
export type AspectSentimentLabel = "positive" | "neutral" | "negative";
export type IssueCategory = "bug" | "ux_friction" | "feature_request" | "praise";
export type DecisionStatus = "proposed" | "in_progress" | "shipped" | "reverted";
export type OutcomeStatus = "successful" | "partially_successful" | "unsuccessful";
export type MemoryOperation = "retain" | "recall" | "reflect";
export type MemoryStatus = "not_requested" | "requested" | "processing" | "available" | "failed";

export interface ServiceStatus {
  status: string;
  detail: string;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  app: string;
  version: string;
  environment: string;
  database: ServiceStatus;
  groq: ServiceStatus;
  hindsight: ServiceStatus;
}

export interface FeedbackAspect {
  id: string;
  feedback_id: string;
  aspect_name: string;
  sentiment: AspectSentimentLabel;
  sentiment_score: number;
  evidence_quote: string;
  issue_category: IssueCategory;
}

export interface FeedbackItem {
  id: string;
  source: string;
  customer_segment: string;
  raw_text: string;
  overall_sentiment: SentimentLabel;
  sentiment_score: number;
  summary: string;
  is_synthetic: boolean;
  hindsight_retained: boolean;
  memory_status?: MemoryStatus;
  created_at: string;
  aspects: FeedbackAspect[];
}

export interface FeedbackCreatePayload {
  source: string;
  customer_segment: string;
  raw_text: string;
}

export interface OverviewKPIs {
  total_feedback: number;
  avg_sentiment_score: number;
  retained_feedback_count: number;
  synthetic_feedback_count: number;
  total_decisions: number;
  shipped_decisions: number;
  in_progress_decisions: number;
  total_outcomes: number;
  successful_outcomes: number;
  unsuccessful_outcomes: number;
  total_memory_events: number;
}

export interface ReleaseMarker {
  id: string;
  version: string;
  title: string;
  target_aspect: string;
  summary: string;
  release_date: string;
  day?: string;
}

export interface WeekOverWeekStats {
  current_week_count: number;
  previous_week_count: number;
  volume_pct_change: number | null;
  current_week_sentiment: number;
  previous_week_sentiment: number;
  sentiment_delta: number;
  current_week_negative: number;
  previous_week_negative: number;
}

export interface OverviewAnalytics {
  days: number;
  aspect_filter: string | null;
  kpis: OverviewKPIs;
  week_over_week: WeekOverWeekStats;
  sentiment_distribution: { sentiment: string; count: number }[];
  top_aspects: {
    aspect_name: string;
    mention_count: number;
    negative_count: number;
    positive_count: number;
    neutral_count: number;
    avg_sentiment_score: number;
  }[];
  sentiment_trend: { day: string; count: number; negative_count: number; avg_sentiment: number }[];
  channel_distribution: {
    source: string;
    total_count: number;
    negative_count: number;
    avg_sentiment_score: number;
  }[];
  releases: ReleaseMarker[];
}

export interface AspectAnalyticsRow {
  aspect_name: string;
  total_mentions: number;
  positive_count: number;
  neutral_count: number;
  negative_count: number;
  avg_sentiment_score: number;
  bug_count: number;
  ux_friction_count: number;
  feature_request_count: number;
  praise_count: number;
}

export interface AspectAnalyticsResponse {
  days: number;
  aspect_filter: string | null;
  aspects: AspectAnalyticsRow[];
  issue_categories: { issue_category: string; count: number }[];
  aspect_trend: { period: string; count: number; avg_sentiment: number }[];
}

export interface EmergingIssueItem {
  aspect_name: string;
  signal: "newly_emerging" | "rapid_increase" | "growing_negative" | "recurring_historical" | "improving";
  severity: "high" | "medium" | "low";
  priority_score: number;
  recent_total: number;
  recent_negative: number;
  prior_total: number;
  prior_negative: number;
  growth_rate_pct: number | null;
  recent_avg_sentiment: number;
  prior_avg_sentiment: number;
  sentiment_delta: number;
  affected_channels: string[];
  evidence_quotes: string[];
  recommendation: string;
  historical_context: string[];
}

export interface EmergingIssuesResponse {
  recent_days: number;
  min_samples: number;
  items: EmergingIssueItem[];
}

export interface DecisionImpactResponse {
  decision_id: string;
  title: string;
  target_aspect: string;
  release_version?: string | null;
  pivot_date: string;
  window_days: number;
  before: {
    total_count: number;
    negative_count: number;
    positive_count: number;
    avg_sentiment: number | null;
    complaint_rate_pct: number | null;
  };
  after: {
    total_count: number;
    negative_count: number;
    positive_count: number;
    avg_sentiment: number | null;
    complaint_rate_pct: number | null;
  };
  sentiment_delta: number | null;
  complaint_rate_delta_pct: number | null;
  disclaimer: string;
}

export interface DecisionValidateResponse {
  has_warning: boolean;
  risk_level: "high" | "medium" | "low";
  warning_summary: string;
  alternative_recommendation: string;
  referenced_decisions: {
    id: string;
    title: string;
    status: string;
    target_aspect: string;
    outcomes: { outcome_status: string; metric_delta: string; lessons_learned: string }[];
  }[];
  unsuccessful_approaches: {
    id: string;
    title: string;
    status: string;
    target_aspect: string;
    outcomes: { outcome_status: string; metric_delta: string; lessons_learned: string }[];
  }[];
  hindsight_reflection: string;
  recalled_items: Record<string, unknown>[];
  recall_latency_ms: number;
  reflect_latency_ms: number;
}

export interface DecisionOutcome {
  id: string;
  decision_id: string;
  outcome_status: OutcomeStatus;
  impact_summary: string;
  metric_delta: string;
  lessons_learned: string;
  hindsight_retained: boolean;
  memory_status?: MemoryStatus;
  recorded_at: string;
}

export interface Decision {
  id: string;
  title: string;
  target_aspect: string;
  problem_statement: string;
  proposed_action: string;
  rationale: string;
  release_version?: string | null;
  release_date?: string | null;
  override_warning?: boolean;
  status: DecisionStatus;
  ai_recommended: boolean;
  is_synthetic: boolean;
  created_at: string;
  updated_at: string;
  outcomes: DecisionOutcome[];
}

export interface MemoryEvent {
  id: string;
  operation: MemoryOperation;
  bank_id: string;
  query_or_summary: string;
  related_entity_type: string;
  related_entity_id: string | null;
  latency_ms: number;
  created_at: string;
}

export interface MemoryEvidence {
  reflection: string;
  recalled_items: Record<string, unknown>[];
  recall_latency_ms: number;
  reflect_latency_ms: number;
  referenced_decisions?: { id: string; title: string; target_aspect: string; status: string }[];
  past_outcomes?: {
    id: string;
    decision_id: string;
    decision_title: string;
    outcome_status: string;
    metric_delta: string;
    lessons_learned: string;
  }[];
  unsuccessful_approaches?: {
    id: string;
    decision_id: string;
    decision_title: string;
    outcome_status: string;
    metric_delta: string;
    lessons_learned: string;
  }[];
  supporting_feedback_ids?: string[];
}

export interface AssistantCompareResponse {
  query: string;
  analytics_context: string;
  memory_off: { answer: string; latency_ms?: number };
  memory_on: {
    answer: string;
    latency_ms?: number;
    memory_evidence: MemoryEvidence;
  };
}
