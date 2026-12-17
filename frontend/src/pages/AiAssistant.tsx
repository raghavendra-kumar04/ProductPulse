import { useState, type FormEvent } from "react";
import { Brain, Columns2, MessageSquare, Send, Sparkles, ToggleLeft, ToggleRight } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { assistantApi } from "@/lib/api";
import type { MemoryEvidence } from "@/types";

const DEMO_PROMPTS = [
  "How should we improve onboarding for new SMB users?",
  "What worked or failed in Checkout Flow and Pricing?",
  "What are the biggest risks before rolling out to enterprise customers?",
];

interface ChatTurn {
  role: "user" | "assistant";
  content: string;
  memory_enabled?: boolean;
  memory_evidence?: MemoryEvidence | null;
}

export function AiAssistant() {
  const [tab, setTab] = useState<"compare" | "chat">("compare");

  // Compare state
  const [comparePrompt, setComparePrompt] = useState(DEMO_PROMPTS[0]);
  const [comparing, setComparing] = useState(false);
  const [compareOff, setCompareOff] = useState<{ answer: string; latency_ms?: number } | null>(null);
  const [compareOn, setCompareOn] = useState<{
    answer: string;
    latency_ms?: number;
    memory_evidence: MemoryEvidence | null;
  } | null>(null);
  const [loadingOn, setLoadingOn] = useState(false);
  const [compareError, setCompareError] = useState<string | null>(null);

  // Chat state
  const [chatInput, setChatInput] = useState("");
  const [memoryEnabled, setMemoryEnabled] = useState(true);
  const [chatting, setChatting] = useState(false);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [chatError, setChatError] = useState<string | null>(null);

  const handleCompare = async (e: FormEvent) => {
    e.preventDefault();
    const prompt = comparePrompt.trim();
    if (prompt.length < 2) return;
    setComparing(true);
    setLoadingOn(true);
    setCompareOff(null);
    setCompareOn(null);
    setCompareError(null);

    const offPromise = assistantApi
      .chat(prompt, false)
      .then((res) => setCompareOff({ answer: res.answer, latency_ms: res.latency_ms }))
      .catch((err: unknown) => {
        setCompareError(err instanceof Error ? err.message : "Memory OFF request failed.");
      })
      .finally(() => setComparing(false));

    const onPromise = assistantApi
      .chat(prompt, true)
      .then((res) =>
        setCompareOn({
          answer: res.answer,
          latency_ms: res.latency_ms,
          memory_evidence: res.memory_evidence,
        })
      )
      .catch((err: unknown) => {
        setCompareError(err instanceof Error ? err.message : "Memory ON request failed.");
      })
      .finally(() => setLoadingOn(false));

    await Promise.all([offPromise, onPromise]);
  };

  const handleChat = async (e: FormEvent) => {
    e.preventDefault();
    const message = chatInput.trim();
    if (message.length < 2) return;
    setChatInput("");
    setChatError(null);
    setTurns((prev) => [...prev, { role: "user", content: message }]);
    setChatting(true);
    try {
      const res = await assistantApi.chat(message, memoryEnabled);
      setTurns((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.answer,
          memory_enabled: res.memory_enabled,
          memory_evidence: res.memory_evidence,
        },
      ]);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Chat request failed.";
      setChatError(msg);
    } finally {
      setChatting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">AI Product Assistant</h1>
          <p className="text-sm text-muted-foreground">
            Compare stateless LLM advice (Memory OFF) against outcome-aware Hindsight intelligence (Memory ON).
          </p>
        </div>

        <div className="flex rounded-lg border bg-card p-1">
          <button
            type="button"
            onClick={() => setTab("compare")}
            className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
              tab === "compare"
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            <Columns2 className="h-3.5 w-3.5" />
            Memory ON vs OFF
          </button>
          <button
            type="button"
            onClick={() => setTab("chat")}
            className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
              tab === "chat"
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            <MessageSquare className="h-3.5 w-3.5" />
            Conversational Chat
          </button>
        </div>
      </div>

      {tab === "compare" ? (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-primary" />
                Side-by-Side Memory Comparison
              </CardTitle>
              <CardDescription>
                Runs the exact same question through Groq without memory vs. with Hindsight recall + reflect.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-wrap gap-2">
                {DEMO_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => setComparePrompt(prompt)}
                    className="rounded-full border bg-muted/50 px-3 py-1 text-xs text-muted-foreground hover:bg-accent hover:text-foreground"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
              <form onSubmit={handleCompare} className="flex flex-col gap-3 sm:flex-row">
                <Input
                  value={comparePrompt}
                  onChange={(e) => setComparePrompt(e.target.value)}
                  placeholder="Ask a product strategy question..."
                  className="flex-1"
                />
                <Button type="submit" disabled={comparing || loadingOn}>
                  {comparing || loadingOn ? "Running Comparison..." : "Run Side-by-Side"}
                </Button>
              </form>
              {compareError && <p className="text-xs text-rose-600">{compareError}</p>}
            </CardContent>
          </Card>

          {(compareOff || compareOn || loadingOn) && (
            <div className="grid gap-6 lg:grid-cols-2">
              <Card>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <CardTitle>Memory OFF (Stateless)</CardTitle>
                    <div className="flex items-center gap-2">
                      {compareOff?.latency_ms !== undefined && (
                        <span className="text-xs text-muted-foreground">
                          {compareOff.latency_ms}ms
                        </span>
                      )}
                      <Badge variant="secondary">No Historical Memory</Badge>
                    </div>
                  </div>
                  <CardDescription>
                    Identical model &amp; live MongoDB metrics—unaware of past failed or successful experiments.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  {compareOff ? (
                    <div className="whitespace-pre-wrap text-sm leading-relaxed text-foreground">
                      {compareOff.answer}
                    </div>
                  ) : (
                    <p className="py-8 text-center text-sm text-muted-foreground">
                      Generating stateless baseline...
                    </p>
                  )}
                </CardContent>
              </Card>

              <Card className="border-primary/40">
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <CardTitle className="flex items-center gap-2">
                      <Brain className="h-4 w-4 text-primary" />
                      Memory ON (Hindsight-Grounded)
                    </CardTitle>
                    <div className="flex items-center gap-2">
                      {compareOn?.latency_ms !== undefined && (
                        <span className="text-xs text-muted-foreground">
                          {compareOn.latency_ms}ms
                        </span>
                      )}
                      <Badge variant="default">Recall + Reflect</Badge>
                    </div>
                  </div>
                  <CardDescription>
                    Grounded in historical customer issues, past decisions, and recorded outcomes.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  {loadingOn && !compareOn ? (
                    <div className="py-10 text-center text-sm text-muted-foreground">
                      Retrieving Hindsight memory (recall + reflect) and synthesizing...
                    </div>
                  ) : compareOn ? (
                    <>
                      <div className="whitespace-pre-wrap text-sm leading-relaxed text-foreground">
                        {compareOn.answer}
                      </div>

                      {compareOn.memory_evidence && (
                        <div className="rounded-lg border bg-muted/40 p-3 space-y-2.5 text-xs">
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-foreground">
                              Retrieved Hindsight Evidence
                            </span>
                            <span className="text-muted-foreground">
                              recall {compareOn.memory_evidence.recall_latency_ms}ms · reflect{" "}
                              {compareOn.memory_evidence.reflect_latency_ms}ms
                            </span>
                          </div>

                          {compareOn.memory_evidence.unsuccessful_approaches &&
                            compareOn.memory_evidence.unsuccessful_approaches.length > 0 && (
                              <div className="rounded border border-rose-200 bg-rose-50/70 p-2 space-y-1">
                                <p className="font-semibold text-rose-800">
                                  Unsuccessful Approaches Identified:
                                </p>
                                {compareOn.memory_evidence.unsuccessful_approaches.map((u) => (
                                  <p key={u.id} className="text-[11px] text-rose-900">
                                    • <span className="font-medium">{u.decision_title}</span> (
                                    {u.metric_delta || u.outcome_status}): {u.lessons_learned}
                                  </p>
                                ))}
                              </div>
                            )}

                          {compareOn.memory_evidence.referenced_decisions &&
                            compareOn.memory_evidence.referenced_decisions.length > 0 && (
                              <div>
                                <p className="font-medium text-foreground">
                                  Historical Decisions Referenced (
                                  {compareOn.memory_evidence.referenced_decisions.length}):
                                </p>
                                <div className="mt-1 flex flex-wrap gap-1.5">
                                  {compareOn.memory_evidence.referenced_decisions.map((d) => (
                                    <Badge key={d.id} variant="outline" className="text-[10px]">
                                      {d.title} [{d.status}]
                                    </Badge>
                                  ))}
                                </div>
                              </div>
                            )}

                          {compareOn.memory_evidence.supporting_feedback_ids &&
                            compareOn.memory_evidence.supporting_feedback_ids.length > 0 && (
                              <p className="text-[11px] text-muted-foreground">
                                <span className="font-medium text-foreground">
                                  Supporting Feedback IDs:
                                </span>{" "}
                                {compareOn.memory_evidence.supporting_feedback_ids
                                  .slice(0, 4)
                                  .map((id) => id.slice(0, 8))
                                  .join(", ")}
                              </p>
                            )}

                          {compareOn.memory_evidence.reflection && (
                            <p className="text-muted-foreground">
                              <span className="font-medium text-foreground">
                                Hindsight Reflection:
                              </span>{" "}
                              {compareOn.memory_evidence.reflection}
                            </p>
                          )}
                          {compareOn.memory_evidence.recalled_items.length > 0 && (
                            <div className="space-y-1 pt-1">
                              <p className="font-medium text-foreground">
                                Recalled Memories (
                                {compareOn.memory_evidence.recalled_items.length}):
                              </p>
                              {compareOn.memory_evidence.recalled_items.map((item, idx) => (
                                <div key={idx} className="rounded border bg-card p-2 text-[11px]">
                                  {String(item.text ?? item.content ?? JSON.stringify(item))}
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                    </>
                  ) : null}
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      ) : (
        <Card>
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle>Conversational Product Assistant</CardTitle>
              <CardDescription>
                Ask follow-up questions about customer feedback, aspects, and product decisions.
              </CardDescription>
            </div>
            <button
              type="button"
              onClick={() => setMemoryEnabled((v) => !v)}
              className="flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium hover:bg-accent"
            >
              {memoryEnabled ? (
                <ToggleRight className="h-4 w-4 text-primary" />
              ) : (
                <ToggleLeft className="h-4 w-4 text-muted-foreground" />
              )}
              Hindsight Memory: {memoryEnabled ? "ON" : "OFF"}
            </button>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="max-h-[440px] space-y-3 overflow-y-auto rounded-lg border bg-muted/20 p-4">
              {turns.length === 0 ? (
                <p className="py-12 text-center text-sm text-muted-foreground">
                  Start a conversation—try asking about Onboarding, Checkout Flow, or Pricing.
                </p>
              ) : (
                turns.map((turn, idx) => (
                  <div
                    key={idx}
                    className={`rounded-lg p-3 text-sm ${
                      turn.role === "user"
                        ? "ml-auto max-w-[80%] bg-primary text-primary-foreground"
                        : "mr-auto max-w-[90%] border bg-card"
                    }`}
                  >
                    {turn.role === "assistant" && (
                      <div className="mb-1.5 flex items-center gap-2">
                        <Badge variant={turn.memory_enabled ? "default" : "secondary"}>
                          {turn.memory_enabled ? "Memory ON" : "Memory OFF"}
                        </Badge>
                        {turn.memory_evidence && (
                          <span className="text-[11px] text-muted-foreground">
                            {turn.memory_evidence.recalled_items.length} memories recalled
                          </span>
                        )}
                      </div>
                    )}
                    <p className="whitespace-pre-wrap leading-relaxed">{turn.content}</p>
                  </div>
                ))
              )}
            </div>

            {chatError && <p className="text-xs text-rose-600">{chatError}</p>}

            <form onSubmit={handleChat} className="flex gap-2">
              <Input
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder="Ask ProductPulse AI..."
                disabled={chatting}
              />
              <Button type="submit" disabled={chatting || chatInput.trim().length < 2}>
                <Send className="h-4 w-4" />
                {chatting ? "Thinking..." : "Send"}
              </Button>
            </form>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
