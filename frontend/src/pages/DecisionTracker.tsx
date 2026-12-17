import { useEffect, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  BarChart2,
  Brain,
  CheckCircle2,
  GitPullRequest,
  PlusCircle,
  ShieldAlert,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { decisionsApi } from "@/lib/api";
import { formatDate, formatScore } from "@/lib/utils";
import type {
  Decision,
  DecisionImpactResponse,
  DecisionStatus,
  DecisionValidateResponse,
  OutcomeStatus,
} from "@/types";

function outcomeVariant(status: OutcomeStatus) {
  if (status === "successful") return "success";
  if (status === "unsuccessful") return "destructive";
  return "warning";
}

export function DecisionTracker() {
  const [decisions, setDecisions] = useState<Decision[]>([]);
  const [loading, setLoading] = useState(true);

  // New decision form + Failure Prevention Validation
  const [title, setTitle] = useState("");
  const [targetAspect, setTargetAspect] = useState("Onboarding");
  const [releaseVersion, setReleaseVersion] = useState("");
  const [problemStatement, setProblemStatement] = useState("");
  const [proposedAction, setProposedAction] = useState("");
  const [rationale, setRationale] = useState("");
  const [validating, setValidating] = useState(false);
  const [validation, setValidation] = useState<DecisionValidateResponse | null>(null);
  const [overrideWarning, setOverrideWarning] = useState(false);
  const [creating, setCreating] = useState(false);

  // Before/After Impact per decision
  const [impactByDecision, setImpactByDecision] = useState<Record<string, DecisionImpactResponse>>({});
  const [loadingImpactId, setLoadingImpactId] = useState<string | null>(null);

  // Outcome form per decision
  const [activeDecisionId, setActiveDecisionId] = useState<string | null>(null);
  const [outcomeStatus, setOutcomeStatus] = useState<OutcomeStatus>("successful");
  const [impactSummary, setImpactSummary] = useState("");
  const [metricDelta, setMetricDelta] = useState("");
  const [lessonsLearned, setLessonsLearned] = useState("");
  const [savingOutcome, setSavingOutcome] = useState(false);

  const loadDecisions = async () => {
    setLoading(true);
    try {
      const list = await decisionsApi.list();
      setDecisions(list);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDecisions();
  }, []);

  const handleValidate = async () => {
    if (title.trim().length < 3 || proposedAction.trim().length < 5) return;
    setValidating(true);
    setOverrideWarning(false);
    try {
      const res = await decisionsApi.validate({
        title: title.trim(),
        target_aspect: targetAspect.trim(),
        problem_statement: problemStatement.trim(),
        proposed_action: proposedAction.trim(),
      });
      setValidation(res);
    } finally {
      setValidating(false);
    }
  };

  const handleCreateDecision = async (e: FormEvent) => {
    e.preventDefault();
    if (validation?.has_warning && !overrideWarning) return;
    setCreating(true);
    try {
      const created = await decisionsApi.create({
        title,
        target_aspect: targetAspect,
        problem_statement: problemStatement,
        proposed_action: proposedAction,
        rationale,
        release_version: releaseVersion.trim() || undefined,
        override_warning: overrideWarning,
      });
      setDecisions((prev) => [created, ...prev]);
      setTitle("");
      setReleaseVersion("");
      setProblemStatement("");
      setProposedAction("");
      setRationale("");
      setValidation(null);
      setOverrideWarning(false);
    } finally {
      setCreating(false);
    }
  };

  const handleStatusChange = async (id: string, status: DecisionStatus) => {
    const updated = await decisionsApi.updateStatus(id, status);
    setDecisions((prev) => prev.map((d) => (d.id === id ? updated : d)));
  };

  const handleAnalyzeImpact = async (id: string) => {
    setLoadingImpactId(id);
    try {
      const res = await decisionsApi.impact(id, 14);
      setImpactByDecision((prev) => ({ ...prev, [id]: res }));
    } finally {
      setLoadingImpactId(null);
    }
  };

  const handleRecordOutcome = async (e: FormEvent, decisionId: string) => {
    e.preventDefault();
    setSavingOutcome(true);
    try {
      const outcome = await decisionsApi.recordOutcome(decisionId, {
        outcome_status: outcomeStatus,
        impact_summary: impactSummary,
        metric_delta: metricDelta,
        lessons_learned: lessonsLearned,
      });
      setDecisions((prev) =>
        prev.map((d) =>
          d.id === decisionId ? { ...d, outcomes: [outcome, ...d.outcomes] } : d
        )
      );
      setActiveDecisionId(null);
      setImpactSummary("");
      setMetricDelta("");
      setLessonsLearned("");
    } finally {
      setSavingOutcome(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Decision &amp; Outcome Tracker</h1>
        <p className="text-sm text-muted-foreground">
          Validate proposed decisions against Hindsight history, analyze before/after feedback shifts, and retain outcomes.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <PlusCircle className="h-4 w-4 text-primary" />
            Propose &amp; Validate Product Decision
          </CardTitle>
          <CardDescription>
            Check Hindsight memory for past failed or reverted approaches before finalizing
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreateDecision} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="sm:col-span-1">
                <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Decision Title</label>
                <Input
                  value={title}
                  onChange={(e) => {
                    setTitle(e.target.value);
                    setValidation(null);
                  }}
                  placeholder="e.g., Launch 4-step modal tooltip tour"
                  required
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Target Aspect</label>
                <Input
                  value={targetAspect}
                  onChange={(e) => {
                    setTargetAspect(e.target.value);
                    setValidation(null);
                  }}
                  placeholder="e.g., Onboarding, Checkout Flow"
                  required
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Release Tag (optional)</label>
                <Input
                  value={releaseVersion}
                  onChange={(e) => setReleaseVersion(e.target.value)}
                  placeholder="e.g., v2.6.0"
                />
              </div>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Problem Statement</label>
                <Textarea
                  value={problemStatement}
                  onChange={(e) => setProblemStatement(e.target.value)}
                  placeholder="What customer issue triggered this decision?"
                  required
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Proposed Action</label>
                <Textarea
                  value={proposedAction}
                  onChange={(e) => {
                    setProposedAction(e.target.value);
                    setValidation(null);
                  }}
                  placeholder="What solution is being implemented?"
                  required
                />
              </div>
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Rationale (optional)</label>
              <Input
                value={rationale}
                onChange={(e) => setRationale(e.target.value)}
                placeholder="Why this approach?"
              />
            </div>

            {validation && (
              <div
                className={`rounded-lg border p-4 space-y-3 text-sm ${
                  validation.has_warning
                    ? "border-rose-300 bg-rose-50/70"
                    : "border-emerald-200 bg-emerald-50/70"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    {validation.has_warning ? (
                      <ShieldAlert className="h-4 w-4 text-rose-600" />
                    ) : (
                      <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    )}
                    <span className="font-semibold">
                      {validation.has_warning
                        ? `Historical Failure Prevention Warning (${validation.risk_level.toUpperCase()} risk)`
                        : "No Conflicting Past Failures Found in Hindsight"}
                    </span>
                  </div>
                  <span className="text-xs text-muted-foreground">
                    recall {validation.recall_latency_ms}ms · reflect {validation.reflect_latency_ms}ms
                  </span>
                </div>

                {validation.has_warning && (
                  <>
                    <p className="text-xs text-rose-900">{validation.warning_summary}</p>
                    {validation.alternative_recommendation && (
                      <div className="rounded-md border border-emerald-200 bg-card p-3 text-xs">
                        <span className="font-semibold text-emerald-700">
                          Grounded Alternative Recommendation:{" "}
                        </span>
                        {validation.alternative_recommendation}
                      </div>
                    )}
                    {validation.unsuccessful_approaches.length > 0 && (
                      <div className="space-y-1 text-xs">
                        <p className="font-semibold text-rose-900">Referenced Past Failures:</p>
                        {validation.unsuccessful_approaches.map((u) => (
                          <div key={u.id} className="rounded border border-rose-200 bg-card px-2.5 py-1.5">
                            <span className="font-medium">{u.title}</span> ({u.status}) —{" "}
                            {u.outcomes.map((o) => o.lessons_learned).join(" ")}
                          </div>
                        ))}
                      </div>
                    )}
                    <label className="flex items-center gap-2 pt-1 text-xs font-medium text-rose-900 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={overrideWarning}
                        onChange={(e) => setOverrideWarning(e.target.checked)}
                      />
                      I have reviewed the historical warning and want to proceed anyway
                    </label>
                  </>
                )}
              </div>
            )}

            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={handleValidate}
                disabled={validating || title.trim().length < 3 || proposedAction.trim().length < 5}
              >
                <Brain className="h-4 w-4" />
                {validating ? "Checking Hindsight..." : "Validate Against History"}
              </Button>
              <Button
                type="submit"
                disabled={creating || Boolean(validation?.has_warning && !overrideWarning)}
              >
                {creating ? "Saving & Retaining..." : "Create Decision"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <div className="space-y-4">
        {loading ? (
          <p className="py-8 text-center text-sm text-muted-foreground">Loading decisions...</p>
        ) : decisions.length === 0 ? (
          <p className="py-8 text-center text-sm text-muted-foreground">No decisions tracked yet.</p>
        ) : (
          decisions.map((dec) => {
            const impact = impactByDecision[dec.id];
            return (
              <Card key={dec.id}>
                <CardHeader className="pb-3">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <GitPullRequest className="h-4 w-4 text-primary" />
                        <CardTitle>{dec.title}</CardTitle>
                        <Badge variant="outline">{dec.target_aspect}</Badge>
                        {dec.release_version && <Badge variant="secondary">{dec.release_version}</Badge>}
                        {dec.override_warning && <Badge variant="destructive">Warning Overridden</Badge>}
                        {dec.ai_recommended && <Badge variant="default">AI Recommended</Badge>}
                        {dec.is_synthetic && <Badge variant="warning">Synthetic Demo</Badge>}
                      </div>
                      <CardDescription>Created {formatDate(dec.created_at)}</CardDescription>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Select
                        className="w-36"
                        value={dec.status}
                        onChange={(e) => handleStatusChange(dec.id, e.target.value as DecisionStatus)}
                      >
                        <option value="proposed">Proposed</option>
                        <option value="in_progress">In Progress</option>
                        <option value="shipped">Shipped</option>
                        <option value="reverted">Reverted</option>
                      </Select>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleAnalyzeImpact(dec.id)}
                        disabled={loadingImpactId === dec.id}
                      >
                        <BarChart2 className="h-3.5 w-3.5" />
                        {loadingImpactId === dec.id ? "Analyzing..." : "Analyze Impact"}
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          setActiveDecisionId(activeDecisionId === dec.id ? null : dec.id)
                        }
                      >
                        Record Outcome
                      </Button>
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid gap-3 text-sm sm:grid-cols-2">
                    <div className="rounded-md bg-muted/50 p-3">
                      <p className="text-xs font-semibold text-muted-foreground">Problem</p>
                      <p className="mt-1">{dec.problem_statement}</p>
                    </div>
                    <div className="rounded-md bg-muted/50 p-3">
                      <p className="text-xs font-semibold text-muted-foreground">Action</p>
                      <p className="mt-1">{dec.proposed_action}</p>
                    </div>
                  </div>

                  {impact && (
                    <div className="rounded-lg border bg-primary/5 p-3.5 space-y-2 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-foreground">
                          Observed Before / After Impact (±{impact.window_days}d around{" "}
                          {formatDate(impact.pivot_date)})
                        </span>
                        {impact.sentiment_delta !== null && (
                          <Badge variant={impact.sentiment_delta >= 0 ? "success" : "destructive"}>
                            Sentiment Δ {formatScore(impact.sentiment_delta)}
                          </Badge>
                        )}
                      </div>
                      <div className="grid gap-3 sm:grid-cols-2">
                        <div className="rounded border bg-card p-2.5">
                          <p className="font-semibold text-muted-foreground">Before Intervention</p>
                          <p className="mt-1">
                            Samples: {impact.before.total_count} ({impact.before.negative_count} neg) · Avg:{" "}
                            {impact.before.avg_sentiment !== null
                              ? formatScore(impact.before.avg_sentiment)
                              : "N/A"}
                          </p>
                        </div>
                        <div className="rounded border bg-card p-2.5">
                          <p className="font-semibold text-muted-foreground">After Intervention</p>
                          <p className="mt-1">
                            Samples: {impact.after.total_count} ({impact.after.negative_count} neg) · Avg:{" "}
                            {impact.after.avg_sentiment !== null
                              ? formatScore(impact.after.avg_sentiment)
                              : "N/A"}
                          </p>
                        </div>
                      </div>
                      <p className="italic text-[11px] text-muted-foreground">{impact.disclaimer}</p>
                    </div>
                  )}

                  {activeDecisionId === dec.id && (
                    <form
                      onSubmit={(e) => handleRecordOutcome(e, dec.id)}
                      className="rounded-lg border bg-accent/30 p-4 space-y-3"
                    >
                      <p className="text-sm font-semibold">Record Real-World Outcome</p>
                      <div className="grid gap-3 sm:grid-cols-2">
                        <Select
                          value={outcomeStatus}
                          onChange={(e) => setOutcomeStatus(e.target.value as OutcomeStatus)}
                        >
                          <option value="successful">Successful</option>
                          <option value="partially_successful">Partially Successful</option>
                          <option value="unsuccessful">Unsuccessful</option>
                        </Select>
                        <Input
                          value={metricDelta}
                          onChange={(e) => setMetricDelta(e.target.value)}
                          placeholder="Metric delta (e.g., -28% drop-off)"
                        />
                      </div>
                      <Textarea
                        value={impactSummary}
                        onChange={(e) => setImpactSummary(e.target.value)}
                        placeholder="Summarize what happened after shipping..."
                        required
                      />
                      <Textarea
                        value={lessonsLearned}
                        onChange={(e) => setLessonsLearned(e.target.value)}
                        placeholder="Key lessons learned for future decisions..."
                        required
                      />
                      <div className="flex gap-2">
                        <Button type="submit" size="sm" disabled={savingOutcome}>
                          {savingOutcome ? "Retaining Outcome..." : "Save & Retain in Hindsight"}
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          onClick={() => setActiveDecisionId(null)}
                        >
                          Cancel
                        </Button>
                      </div>
                    </form>
                  )}

                  {dec.outcomes.length > 0 && (
                    <div className="space-y-2">
                      <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                        Recorded Outcomes
                      </p>
                      {dec.outcomes.map((out) => (
                        <div key={out.id} className="rounded-lg border p-3 text-sm space-y-1.5">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex items-center gap-2">
                              <Badge variant={outcomeVariant(out.outcome_status)}>
                                {out.outcome_status === "unsuccessful" ? (
                                  <AlertTriangle className="mr-1 h-3 w-3" />
                                ) : (
                                  <CheckCircle2 className="mr-1 h-3 w-3" />
                                )}
                                {out.outcome_status.replace("_", " ")}
                              </Badge>
                              {out.metric_delta && (
                                <Badge variant="secondary">{out.metric_delta}</Badge>
                              )}
                              {out.hindsight_retained && (
                                <Badge variant="default">
                                  <Brain className="mr-1 h-3 w-3" />
                                  Retained
                                </Badge>
                              )}
                            </div>
                            <span className="text-xs text-muted-foreground">
                              {formatDate(out.recorded_at)}
                            </span>
                          </div>
                          <p>{out.impact_summary}</p>
                          <p className="text-xs text-muted-foreground">
                            <span className="font-semibold text-foreground">Lessons Learned:</span>{" "}
                            {out.lessons_learned}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </CardContent>
              </Card>
            );
          })
        )}
      </div>
    </div>
  );
}
