import { useEffect, useState, type FormEvent } from "react";
import { Brain, Clock, Search, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { memoryApi } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import type { MemoryEvent } from "@/types";

const PRESET_QUERIES = [
  "What happened with the onboarding tooltip tour?",
  "Which checkout improvements worked for SMB customers?",
  "What enterprise security blockers were reported?",
];

export function MemoryExplorer() {
  const [query, setQuery] = useState(PRESET_QUERIES[0]);
  const [mode, setMode] = useState<"recall" | "reflect">("reflect");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [recallResults, setRecallResults] = useState<Record<string, unknown>[] | null>(null);
  const [reflectText, setReflectText] = useState<string | null>(null);
  const [lastLatency, setLastLatency] = useState<number | null>(null);

  const [events, setEvents] = useState<MemoryEvent[]>([]);

  const loadEvents = async () => {
    try {
      const list = await memoryApi.events(25);
      setEvents(list);
    } catch {
      // Ignore if DB not configured yet
    }
  };

  useEffect(() => {
    loadEvents();
  }, []);

  const handleRun = async (e: FormEvent) => {
    e.preventDefault();
    if (query.trim().length < 2) return;
    setRunning(true);
    setError(null);
    try {
      if (mode === "recall") {
        const res = await memoryApi.recall(query.trim());
        setRecallResults(res.results);
        setReflectText(null);
        setLastLatency(res.latency_ms);
      } else {
        const res = await memoryApi.reflect(query.trim());
        setReflectText(res.text);
        setRecallResults(null);
        setLastLatency(res.latency_ms);
      }
      await loadEvents();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Hindsight query failed.";
      setError(msg);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Hindsight Memory Explorer</h1>
        <p className="text-sm text-muted-foreground">
          Directly query Hindsight Cloud using <code className="font-mono">recall</code> (multi-strategy retrieval) and{" "}
          <code className="font-mono">reflect</code> (outcome-aware synthesis), plus inspect live memory traces.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Brain className="h-4 w-4 text-primary" />
            Query Persistent Agent Memory
          </CardTitle>
          <CardDescription>
            Test how Hindsight remembers historical complaints, past decisions, and unsuccessful approaches.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {PRESET_QUERIES.map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => setQuery(q)}
                className="rounded-full border bg-muted/50 px-3 py-1 text-xs text-muted-foreground hover:bg-accent hover:text-foreground"
              >
                {q}
              </button>
            ))}
          </div>

          <form onSubmit={handleRun} className="flex flex-col gap-3 sm:flex-row">
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask Hindsight memory..."
              className="flex-1"
            />
            <div className="flex gap-2">
              <Button
                type="submit"
                variant={mode === "recall" ? "default" : "outline"}
                onClick={() => setMode("recall")}
                disabled={running}
              >
                <Search className="h-4 w-4" />
                Recall
              </Button>
              <Button
                type="submit"
                variant={mode === "reflect" ? "default" : "outline"}
                onClick={() => setMode("reflect")}
                disabled={running}
              >
                <Sparkles className="h-4 w-4" />
                Reflect
              </Button>
            </div>
          </form>

          {error && <p className="text-xs text-rose-600">{error}</p>}

          {reflectText !== null && (
            <div className="rounded-lg border bg-primary/5 p-4 space-y-2">
              <div className="flex items-center justify-between">
                <Badge variant="default">Hindsight Reflect Synthesis</Badge>
                {lastLatency !== null && (
                  <span className="text-xs text-muted-foreground">{lastLatency} ms</span>
                )}
              </div>
              <p className="whitespace-pre-wrap text-sm leading-relaxed">{reflectText}</p>
            </div>
          )}

          {recallResults !== null && (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Badge variant="secondary">Recalled Items ({recallResults.length})</Badge>
                {lastLatency !== null && (
                  <span className="text-xs text-muted-foreground">{lastLatency} ms</span>
                )}
              </div>
              {recallResults.length === 0 ? (
                <p className="text-sm text-muted-foreground">No matching memories recalled.</p>
              ) : (
                <div className="space-y-2">
                  {recallResults.map((item, idx) => (
                    <div key={idx} className="rounded-lg border bg-muted/40 p-3 text-xs">
                      <p className="whitespace-pre-wrap text-foreground">
                        {String(item.text ?? item.content ?? JSON.stringify(item))}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Clock className="h-4 w-4 text-primary" />
            Recent Memory Operation Traces ({events.length})
          </CardTitle>
          <CardDescription>Audit log of every retain, recall, and reflect call</CardDescription>
        </CardHeader>
        <CardContent>
          {events.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">
              No memory operations logged yet.
            </p>
          ) : (
            <div className="space-y-2">
              {events.map((ev) => (
                <div
                  key={ev.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs"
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
                    <Badge variant="outline">{ev.related_entity_type}</Badge>
                    <span className="truncate text-foreground">{ev.query_or_summary}</span>
                  </div>
                  <div className="flex items-center gap-3 text-muted-foreground shrink-0">
                    <span>{ev.latency_ms} ms</span>
                    <span>{formatDate(ev.created_at)}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
