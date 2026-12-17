import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  Brain,
  GitPullRequest,
  MessageSquare,
  RefreshCw,
  Sparkles,
  TrendingUp,
  UploadCloud,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { analyticsApi, feedbackApi, memoryApi } from "@/lib/api";
import { formatDate, formatScore } from "@/lib/utils";
import type { EmergingIssueItem, MemoryEvent, OverviewAnalytics } from "@/types";

function severityVariant(severity: string) {
  if (severity === "high") return "destructive";
  if (severity === "medium") return "warning";
  return "success";
}

export function OverviewDashboard() {
  const navigate = useNavigate();
  const [days, setDays] = useState(90);
  const [aspectFilter, setAspectFilter] = useState("");
  const [data, setData] = useState<OverviewAnalytics | null>(null);
  const [emerging, setEmerging] = useState<EmergingIssueItem[]>([]);
  const [emergingLoading, setEmergingLoading] = useState(false);
  const [events, setEvents] = useState<MemoryEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [seeding, setSeeding] = useState(false);

  const loadAll = async (selectedDays = days, selectedAspect = aspectFilter) => {
    setLoading(true);
    setEmergingLoading(true);

    // Load fast MongoDB analytics + memory_events immediately without blocking on Hindsight
    const overviewPromise = Promise.all([
      analyticsApi.overview({
        days: selectedDays,
        aspect: selectedAspect || undefined,
      }),
      memoryApi.events(8).catch(() => []),
    ])
      .then(([ov, ev]) => {
        setData(ov);
        setEvents(ev);
        setError(null);
      })
      .catch(() => {
        setError("Could not load analytics. Verify backend and MongoDB connection.");
      })
      .finally(() => {
        setLoading(false);
      });

    // Load Emerging Issue Radar (includes Hindsight recall) independently
    const emergingPromise = analyticsApi
      .emerging({ recent_days: 14, min_samples: 3 })
      .then((em) => setEmerging(em.items ?? []))
      .catch(() => setEmerging([]))
      .finally(() => setEmergingLoading(false));

    await Promise.all([overviewPromise, emergingPromise]);
  };

  useEffect(() => {
    loadAll(days, aspectFilter);
  }, [days, aspectFilter]);

  const handleLoadSample = async () => {
    setSeeding(true);
    try {
      await feedbackApi.seed();
      await loadAll(days, aspectFilter);
    } catch {
      setError("Failed to load sample data. Check backend and MongoDB connection.");
    } finally {
      setSeeding(false);
    }
  };

  if (loading && !data) {
    return <div className="py-12 text-center text-sm text-muted-foreground">Loading dashboard...</div>;
  }

  if (error || !data) {
    return (
      <Card className="border-rose-200 bg-rose-50/60">
        <CardContent className="flex items-center gap-3 p-5 text-sm text-rose-800">
          <AlertCircle className="h-5 w-5 shrink-0" />
          <span>{error ?? "No analytics data available."}</span>
        </CardContent>
      </Card>
    );
  }

  const { kpis, week_over_week: wow, top_aspects, sentiment_trend, channel_distribution, releases } = data;
  const aspectOptions = top_aspects.map((a) => a.aspect_name);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Overview Dashboard</h1>
          <p className="text-sm text-muted-foreground">
            Temporal sentiment intelligence, emerging issue radar, and live Hindsight memory activity.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {kpis.synthetic_feedback_count > 0 && (
            <Badge variant="warning">
              Includes {kpis.synthetic_feedback_count} synthetic demo items
            </Badge>
          )}
          <Select
            className="w-32"
            value={String(days)}
            onChange={(e) => setDays(Number(e.target.value))}
          >
            <option value="7">Last 7 days</option>
            <option value="30">Last 30 days</option>
            <option value="90">Last 90 days</option>
          </Select>
          <Select
            className="w-44"
            value={aspectFilter}
            onChange={(e) => setAspectFilter(e.target.value)}
          >
            <option value="">All Product Aspects</option>
            {aspectOptions.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </Select>
        </div>
      </div>

      {kpis.total_feedback === 0 && (
        <Card className="border-primary/30 bg-primary/5">
          <CardContent className="flex flex-col items-start justify-between gap-4 p-5 sm:flex-row sm:items-center">
            <div className="space-y-1">
              <p className="text-sm font-semibold text-foreground">
                No customer feedback data found yet
              </p>
              <p className="text-xs text-muted-foreground">
                Upload or drag &amp; drop a <code className="font-mono">.csv</code> /{" "}
                <code className="font-mono">.json</code> dataset in Feedback Inbox, or load our
                clearly labeled 90-day synthetic demo dataset.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <Button size="sm" onClick={() => navigate("/inbox")}>
                <UploadCloud className="h-4 w-4" />
                Upload / Drag &amp; Drop Data
              </Button>
              <Button size="sm" variant="outline" onClick={handleLoadSample} disabled={seeding}>
                {seeding ? (
                  <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Sparkles className="h-3.5 w-3.5" />
                )}
                Load Sample Data
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Total Feedback ({days}d)</CardTitle>
            <MessageSquare className="h-4 w-4 text-primary" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{kpis.total_feedback}</div>
            <p className="mt-1 text-xs text-muted-foreground">
              WoW: {wow.current_week_count} vs {wow.previous_week_count}{" "}
              {wow.volume_pct_change !== null ? `(${wow.volume_pct_change > 0 ? "+" : ""}${wow.volume_pct_change}%)` : ""}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Avg Sentiment</CardTitle>
            <TrendingUp className="h-4 w-4 text-primary" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{formatScore(kpis.avg_sentiment_score)}</div>
            <p className="mt-1 text-xs text-muted-foreground">
              WoW shift: {formatScore(wow.sentiment_delta)}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Decisions &amp; Outcomes</CardTitle>
            <GitPullRequest className="h-4 w-4 text-primary" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {kpis.total_decisions}{" "}
              <span className="text-sm font-normal text-muted-foreground">/ {kpis.total_outcomes} outcomes</span>
            </div>
            <p className="mt-1 text-xs text-muted-foreground">
              {kpis.successful_outcomes} successful · {kpis.unsuccessful_outcomes} unsuccessful
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Hindsight Memory</CardTitle>
            <Brain className="h-4 w-4 text-primary" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{kpis.total_memory_events}</div>
            <p className="mt-1 text-xs text-muted-foreground">
              {kpis.retained_feedback_count} feedback retained
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Temporal Sentiment Timeline with Release Markers */}
      <Card>
        <CardHeader>
          <CardTitle>Sentiment Timeline &amp; Product Releases</CardTitle>
          <CardDescription>
            Daily average sentiment with vertical markers for shipped/reverted product releases
          </CardDescription>
        </CardHeader>
        <CardContent className="h-72">
          {sentiment_trend.length === 0 ? (
            <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
              No timeline data in this window.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={sentiment_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="day" tick={{ fontSize: 11 }} />
                <YAxis domain={[-1, 1]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line
                  type="monotone"
                  dataKey="avg_sentiment"
                  name="Avg Sentiment"
                  stroke="#2563eb"
                  strokeWidth={2}
                  dot={{ r: 2 }}
                />
                {releases.map((rel) =>
                  rel.day ? (
                    <ReferenceLine
                      key={rel.id}
                      x={rel.day}
                      stroke="#f59e0b"
                      strokeDasharray="4 4"
                      label={{ value: rel.version, position: "top", fontSize: 10, fill: "#b45309" }}
                    />
                  ) : null
                )}
              </LineChart>
            </ResponsiveContainer>
          )}
        </CardContent>
      </Card>

      {/* Emerging Issue Radar */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-amber-600" />
            Emerging Issue Radar (14d vs. Prior 14d)
          </CardTitle>
          <CardDescription>
            Automated spike, regression, recurring pattern, and recovery detection backed by MongoDB &amp; Hindsight
          </CardDescription>
        </CardHeader>
        <CardContent>
          {emergingLoading && emerging.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">
              Analyzing emerging shifts &amp; recalling Hindsight context...
            </p>
          ) : emerging.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">
              No emerging shifts meet the minimum sample threshold yet.
            </p>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {emerging.map((item) => (
                <div key={item.aspect_name} className="rounded-lg border p-4 space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm">{item.aspect_name}</span>
                      <Badge variant={severityVariant(item.severity)}>{item.severity}</Badge>
                      <Badge variant="outline">{item.signal.replace("_", " ")}</Badge>
                    </div>
                    <span className="text-xs font-medium text-muted-foreground">
                      {item.growth_rate_pct !== null
                        ? `${item.growth_rate_pct > 0 ? "+" : ""}${item.growth_rate_pct}% neg`
                        : `${item.recent_negative} new neg`}
                    </span>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Recent: {item.recent_negative}/{item.recent_total} neg (avg {formatScore(item.recent_avg_sentiment)}) ·
                    Prior: {item.prior_negative}/{item.prior_total} neg · Channels: {item.affected_channels.join(", ")}
                  </p>
                  <p className="text-xs text-foreground">{item.recommendation}</p>
                  {item.historical_context.length > 0 && (
                    <div className="rounded bg-primary/5 p-2 text-[11px] text-muted-foreground">
                      <span className="font-semibold text-primary">Hindsight Context: </span>
                      {item.historical_context[0]}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Cross-Channel Complaint Distribution */}
        <Card>
          <CardHeader>
            <CardTitle>Cross-Channel Distribution</CardTitle>
            <CardDescription>Total vs. negative feedback across all 5 channels</CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            {channel_distribution.length === 0 ? (
              <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
                No channel data yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={channel_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="source" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="total_count" name="Total" fill="#2563eb" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="negative_count" name="Negative" fill="#ef4444" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        {/* Live Hindsight Agent Activity */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-primary" />
              Live Hindsight Agent Activity
            </CardTitle>
            <CardDescription>Recent retain, recall, and reflect operations from memory_events</CardDescription>
          </CardHeader>
          <CardContent>
            {events.length === 0 ? (
              <p className="py-10 text-center text-sm text-muted-foreground">No memory events yet.</p>
            ) : (
              <div className="space-y-2">
                {events.map((ev) => (
                  <div
                    key={ev.id}
                    className="flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      <Badge
                        variant={
                          ev.operation === "retain"
                            ? "success"
                            : ev.operation === "reflect"
                            ? "default"
                            : "secondary"
                        }
                      >
                        {ev.operation}
                      </Badge>
                      <span className="truncate text-foreground">{ev.query_or_summary}</span>
                    </div>
                    <span className="shrink-0 text-muted-foreground">
                      {ev.latency_ms}ms · {formatDate(ev.created_at)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
