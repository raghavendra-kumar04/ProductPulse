import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertCircle, RefreshCw, Sparkles, UploadCloud } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { analyticsApi, feedbackApi } from "@/lib/api";
import { formatScore } from "@/lib/utils";
import type { AspectAnalyticsResponse } from "@/types";

export function AspectAnalytics() {
  const navigate = useNavigate();
  const [days, setDays] = useState(90);
  const [data, setData] = useState<AspectAnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [seeding, setSeeding] = useState(false);

  const loadAspects = (selectedDays = days) => {
    setLoading(true);
    analyticsApi
      .aspects({ days: selectedDays })
      .then((res) => {
        setData(res);
        setError(null);
      })
      .catch(() => {
        setError("Could not load aspect analytics.");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  useEffect(() => {
    loadAspects(days);
  }, [days]);

  const handleLoadSample = async () => {
    setSeeding(true);
    try {
      await feedbackApi.seed();
      loadAspects();
    } finally {
      setSeeding(false);
    }
  };

  if (loading) {
    return <div className="py-12 text-center text-sm text-muted-foreground">Loading aspect analytics...</div>;
  }

  if (error || !data) {
    return (
      <Card className="border-rose-200 bg-rose-50/60">
        <CardContent className="flex items-center gap-3 p-5 text-sm text-rose-800">
          <AlertCircle className="h-5 w-5 shrink-0" />
          <span>{error ?? "No aspect analytics available."}</span>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Aspect Analytics</h1>
          <p className="text-sm text-muted-foreground">
            Deep breakdown of product areas, sentiment polarity, weekly trends, and issue categories.
          </p>
        </div>
        <Select className="w-32" value={String(days)} onChange={(e) => setDays(Number(e.target.value))}>
          <option value="7">Last 7 days</option>
          <option value="30">Last 30 days</option>
          <option value="90">Last 90 days</option>
        </Select>
      </div>

      {data.aspects.length === 0 && (
        <Card className="border-primary/30 bg-primary/5">
          <CardContent className="flex flex-col items-start justify-between gap-4 p-5 sm:flex-row sm:items-center">
            <div className="space-y-1">
              <p className="text-sm font-semibold text-foreground">
                No aspect analytics available yet
              </p>
              <p className="text-xs text-muted-foreground">
                Upload or drag &amp; drop feedback in Feedback Inbox to extract product aspects, or
                load our synthetic sample dataset.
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

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Sentiment Polarity by Product Aspect</CardTitle>
            <CardDescription>Positive, neutral, and negative mention counts per aspect</CardDescription>
          </CardHeader>
          <CardContent className="h-80">
            {data.aspects.length === 0 ? (
              <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
                No aspect data yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.aspects}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="aspect_name" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="positive_count" name="Positive" stackId="a" fill="#10b981" />
                  <Bar dataKey="neutral_count" name="Neutral" stackId="a" fill="#94a3b8" />
                  <Bar dataKey="negative_count" name="Negative" stackId="a" fill="#ef4444" />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Weekly Aspect Sentiment Trend</CardTitle>
            <CardDescription>Average aspect sentiment over time</CardDescription>
          </CardHeader>
          <CardContent className="h-80">
            {data.aspect_trend.length === 0 ? (
              <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
                No trend data yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.aspect_trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                  <YAxis domain={[-1, 1]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="avg_sentiment" name="Avg Sentiment" stroke="#2563eb" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Aspect Health Matrix</CardTitle>
          <CardDescription>Computed directly from stored feedback_items.aspects</CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          {data.aspects.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">No aspect records found.</p>
          ) : (
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b text-xs text-muted-foreground">
                  <th className="py-2 pr-4 font-medium">Aspect</th>
                  <th className="py-2 pr-4 font-medium">Mentions</th>
                  <th className="py-2 pr-4 font-medium">Avg Score</th>
                  <th className="py-2 pr-4 font-medium">Bugs</th>
                  <th className="py-2 pr-4 font-medium">UX Friction</th>
                  <th className="py-2 pr-4 font-medium">Requests</th>
                  <th className="py-2 font-medium">Praise</th>
                </tr>
              </thead>
              <tbody>
                {data.aspects.map((row) => (
                  <tr key={row.aspect_name} className="border-b last:border-0">
                    <td className="py-3 pr-4 font-semibold">{row.aspect_name}</td>
                    <td className="py-3 pr-4">{row.total_mentions}</td>
                    <td className="py-3 pr-4">
                      <Badge
                        variant={
                          row.avg_sentiment_score >= 0.2
                            ? "success"
                            : row.avg_sentiment_score <= -0.2
                            ? "destructive"
                            : "secondary"
                        }
                      >
                        {formatScore(row.avg_sentiment_score)}
                      </Badge>
                    </td>
                    <td className="py-3 pr-4">{row.bug_count}</td>
                    <td className="py-3 pr-4">{row.ux_friction_count}</td>
                    <td className="py-3 pr-4">{row.feature_request_count}</td>
                    <td className="py-3">{row.praise_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
