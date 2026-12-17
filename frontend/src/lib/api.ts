import axios from "axios";
import type {
  AspectAnalyticsResponse,
  AssistantCompareResponse,
  Decision,
  DecisionImpactResponse,
  DecisionOutcome,
  DecisionStatus,
  DecisionValidateResponse,
  EmergingIssuesResponse,
  FeedbackCreatePayload,
  FeedbackItem,
  HealthResponse,
  MemoryEvent,
  MemoryEvidence,
  OutcomeStatus,
  OverviewAnalytics,
} from "@/types";

const baseURL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export const api = axios.create({
  baseURL,
  timeout: 45000,
  headers: { "Content-Type": "application/json" },
});

export const healthApi = {
  get: () => api.get<HealthResponse>("/api/health").then((r) => r.data),
};

export const analyticsApi = {
  overview: (params?: { days?: number; aspect?: string }) =>
    api.get<OverviewAnalytics>("/api/analytics/overview", { params }).then((r) => r.data),
  aspects: (params?: { days?: number; aspect?: string }) =>
    api.get<AspectAnalyticsResponse>("/api/analytics/aspects", { params }).then((r) => r.data),
  emerging: (params?: { recent_days?: number; min_samples?: number }) =>
    api.get<EmergingIssuesResponse>("/api/analytics/emerging", { params }).then((r) => r.data),
};

export const feedbackApi = {
  list: (params?: { aspect?: string; sentiment?: string; source?: string; search?: string }) =>
    api.get<FeedbackItem[]>("/api/feedback", { params }).then((r) => r.data),
  create: (payload: FeedbackCreatePayload) =>
    api.post<FeedbackItem>("/api/feedback", payload).then((r) => r.data),
  importBatch: (items: FeedbackCreatePayload[]) =>
    api
      .post<{
        imported_count: number;
        failed_count: number;
        items: FeedbackItem[];
        errors: string[];
      }>("/api/feedback/import", { items }, { timeout: 120000 })
      .then((r) => r.data),
  seed: () =>
    api.post<{ seeded: boolean; message: string; feedback_count?: number }>("/api/feedback/seed").then((r) => r.data),
};

export const decisionsApi = {
  list: () => api.get<Decision[]>("/api/decisions").then((r) => r.data),
  validate: (payload: {
    title: string;
    target_aspect: string;
    problem_statement: string;
    proposed_action: string;
  }) =>
    api
      .post<DecisionValidateResponse>("/api/decisions/validate", payload, { timeout: 120000 })
      .then((r) => r.data),
  create: (payload: {
    title: string;
    target_aspect: string;
    problem_statement: string;
    proposed_action: string;
    rationale: string;
    release_version?: string;
    override_warning?: boolean;
    ai_recommended?: boolean;
  }) => api.post<Decision>("/api/decisions", payload).then((r) => r.data),
  impact: (id: string, window_days = 14) =>
    api
      .get<DecisionImpactResponse>(`/api/decisions/${id}/impact`, { params: { window_days } })
      .then((r) => r.data),
  updateStatus: (id: string, status: DecisionStatus) =>
    api.patch<Decision>(`/api/decisions/${id}`, { status }).then((r) => r.data),
  recordOutcome: (
    id: string,
    payload: {
      outcome_status: OutcomeStatus;
      impact_summary: string;
      metric_delta: string;
      lessons_learned: string;
    }
  ) => api.post<DecisionOutcome>(`/api/decisions/${id}/outcomes`, payload).then((r) => r.data),
};

export const memoryApi = {
  recall: (query: string) =>
    api
      .post<{
        bank_id: string;
        query: string;
        results: Record<string, unknown>[];
        latency_ms: number;
      }>("/api/memory/recall", { query })
      .then((r) => r.data),
  reflect: (query: string) =>
    api
      .post<{
        bank_id: string;
        query: string;
        text: string;
        based_on: unknown;
        latency_ms: number;
      }>("/api/memory/reflect", { query })
      .then((r) => r.data),
  events: (limit = 30) =>
    api.get<MemoryEvent[]>("/api/memory/events", { params: { limit } }).then((r) => r.data),
};

export const assistantApi = {
  chat: (message: string, memory_enabled: boolean) =>
    api
      .post<{
        memory_enabled: boolean;
        answer: string;
        latency_ms?: number;
        analytics_context: string;
        memory_evidence: MemoryEvidence | null;
      }>("/api/assistant/chat", { message, memory_enabled })
      .then((r) => r.data),
  compare: (message: string) =>
    api
      .post<AssistantCompareResponse>("/api/assistant/compare", { message }, { timeout: 120000 })
      .then((r) => r.data),
};
