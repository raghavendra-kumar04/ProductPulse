import { useEffect, useState, type FormEvent } from "react";
import { Brain, CheckCircle2, Filter, PlusCircle, RefreshCw, Search, Sparkles, UploadCloud } from "lucide-react";
import { BulkImportCard } from "@/components/feedback/BulkImportCard";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { feedbackApi } from "@/lib/api";
import { formatDate, formatScore } from "@/lib/utils";
import type { FeedbackItem } from "@/types";

function sentimentVariant(sentiment: string) {
  if (sentiment === "positive") return "success";
  if (sentiment === "negative") return "destructive";
  if (sentiment === "mixed") return "warning";
  return "secondary";
}

export function FeedbackInbox() {
  const [items, setItems] = useState<FeedbackItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [search, setSearch] = useState("");
  const [sentimentFilter, setSentimentFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");

  // New feedback form
  const [source, setSource] = useState("support_ticket");
  const [segment, setSegment] = useState("smb");
  const [rawText, setRawText] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [seeding, setSeeding] = useState(false);

  const loadItems = async () => {
    setLoading(true);
    try {
      const res = await feedbackApi.list({
        search: search || undefined,
        sentiment: sentimentFilter || undefined,
        source: sourceFilter || undefined,
      });
      setItems(res);
      setError(null);
    } catch {
      setError("Failed to fetch feedback items.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadItems();
  }, [sentimentFilter, sourceFilter]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (rawText.trim().length < 5) return;
    setSubmitting(true);
    setSubmitError(null);
    try {
      const created = await feedbackApi.create({
        source,
        customer_segment: segment,
        raw_text: rawText.trim(),
      });
      setItems((prev) => [created, ...prev]);
      setRawText("");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Analysis failed.";
      setSubmitError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleLoadSample = async () => {
    setSeeding(true);
    try {
      await feedbackApi.seed();
      await loadItems();
    } finally {
      setSeeding(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Customer Feedback Inbox</h1>
        <p className="text-sm text-muted-foreground">
          Ingest customer feedback, run Groq Aspect-Based Sentiment Analysis, and retain memories in Hindsight.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <PlusCircle className="h-4 w-4 text-primary" />
            Analyze New Customer Feedback
          </CardTitle>
          <CardDescription>
            Groq extracts product aspects, sentiment scores, and evidence quotes, then persists them to Hindsight Cloud.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Source</label>
                <Select value={source} onChange={(e) => setSource(e.target.value)}>
                  <option value="support_ticket">Support Ticket</option>
                  <option value="app_review">App Review</option>
                  <option value="sales_call">Sales Call</option>
                  <option value="survey">User Survey</option>
                </Select>
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Customer Segment</label>
                <Select value={segment} onChange={(e) => setSegment(e.target.value)}>
                  <option value="enterprise">Enterprise</option>
                  <option value="smb">SMB</option>
                  <option value="free">Free</option>
                </Select>
              </div>
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Feedback Text</label>
              <Textarea
                value={rawText}
                onChange={(e) => setRawText(e.target.value)}
                placeholder="Paste customer feedback, support ticket, or call notes..."
                required
              />
            </div>
            {submitError && <p className="text-xs text-rose-600">{submitError}</p>}
            <Button type="submit" disabled={submitting || rawText.trim().length < 5}>
              {submitting ? "Analyzing & Retaining..." : "Analyze & Retain Feedback"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <BulkImportCard onImported={(newItems) => setItems((prev) => [...newItems, ...prev])} />

      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <CardTitle className="flex items-center gap-2">
              <Filter className="h-4 w-4 text-primary" />
              Feedback Stream ({items.length})
            </CardTitle>
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative w-56">
                <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                <Input
                  className="pl-8"
                  placeholder="Search text..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && loadItems()}
                />
              </div>
              <Select
                className="w-36"
                value={sentimentFilter}
                onChange={(e) => setSentimentFilter(e.target.value)}
              >
                <option value="">All Sentiments</option>
                <option value="positive">Positive</option>
                <option value="neutral">Neutral</option>
                <option value="negative">Negative</option>
                <option value="mixed">Mixed</option>
              </Select>
              <Select
                className="w-36"
                value={sourceFilter}
                onChange={(e) => setSourceFilter(e.target.value)}
              >
                <option value="">All Sources</option>
                <option value="support_ticket">Support Ticket</option>
                <option value="app_review">App Review</option>
                <option value="sales_call">Sales Call</option>
                <option value="survey">Survey</option>
              </Select>
              <Button variant="outline" size="sm" onClick={loadItems}>
                Apply
              </Button>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          {loading ? (
            <p className="py-8 text-center text-sm text-muted-foreground">Loading feedback...</p>
          ) : error ? (
            <p className="py-8 text-center text-sm text-rose-600">{error}</p>
          ) : items.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-lg border border-dashed bg-muted/20 px-6 py-10 text-center space-y-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-full bg-primary/10 text-primary">
                <UploadCloud className="h-5 w-5" />
              </div>
              <div className="space-y-1">
                <p className="text-sm font-semibold text-foreground">
                  {search || sentimentFilter || sourceFilter
                    ? "No feedback matches your current filters"
                    : "No customer feedback in your inbox yet"}
                </p>
                <p className="max-w-md text-xs text-muted-foreground">
                  Submit a feedback item above, drag &amp; drop a{" "}
                  <code className="font-mono">.csv</code> or <code className="font-mono">.json</code>{" "}
                  file into the Bulk Import dropzone, or load our synthetic sample dataset.
                </p>
              </div>
              {!(search || sentimentFilter || sourceFilter) && (
                <Button type="button" variant="outline" size="sm" onClick={handleLoadSample} disabled={seeding}>
                  {seeding ? (
                    <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Sparkles className="h-3.5 w-3.5" />
                  )}
                  Load Sample Data
                </Button>
              )}
            </div>
          ) : (
            <div className="space-y-4">
              {items.map((item) => (
                <div key={item.id} className="rounded-lg border p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={sentimentVariant(item.overall_sentiment)}>
                        {item.overall_sentiment} ({formatScore(item.sentiment_score)})
                      </Badge>
                      <Badge variant="outline">{item.source}</Badge>
                      <Badge variant="secondary">{item.customer_segment}</Badge>
                      {item.is_synthetic && <Badge variant="warning">Synthetic Demo</Badge>}
                      {(item.memory_status === "available" || item.hindsight_retained) && (
                        <Badge variant="default">
                          <Brain className="mr-1 h-3 w-3" />
                          Memory Available
                        </Badge>
                      )}
                      {item.memory_status === "processing" && (
                        <Badge variant="secondary">Memory Processing</Badge>
                      )}
                      {item.memory_status === "failed" && (
                        <Badge variant="destructive">Retention Failed</Badge>
                      )}
                    </div>
                    <span className="text-xs text-muted-foreground">
                      {formatDate(item.created_at)}
                    </span>
                  </div>

                  <p className="text-sm text-foreground">{item.raw_text}</p>
                  {item.summary && (
                    <p className="text-xs text-muted-foreground">
                      <span className="font-medium text-foreground">AI Summary:</span> {item.summary}
                    </p>
                  )}

                  {item.aspects.length > 0 && (
                    <div className="grid gap-2 pt-1 sm:grid-cols-2">
                      {item.aspects.map((asp) => (
                        <div
                          key={asp.id}
                          className="rounded-md bg-muted/60 px-3 py-2 text-xs"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold">{asp.aspect_name}</span>
                            <div className="flex items-center gap-1.5">
                              <Badge variant="outline" className="text-[10px]">
                                {asp.issue_category}
                              </Badge>
                              <Badge variant={sentimentVariant(asp.sentiment)} className="text-[10px]">
                                {asp.sentiment}
                              </Badge>
                            </div>
                          </div>
                          {asp.evidence_quote && (
                            <p className="mt-1 italic text-muted-foreground">
                              "{asp.evidence_quote}"
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                  {!item.hindsight_retained && (
                    <div className="flex items-center gap-1 text-[11px] text-amber-700">
                      <CheckCircle2 className="h-3 w-3" />
                      Saved in MongoDB (Hindsight retain pending/unavailable)
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
