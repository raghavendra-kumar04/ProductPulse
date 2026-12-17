import { useEffect, useState } from "react";
import { Database, Menu, RefreshCw, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { feedbackApi, healthApi } from "@/lib/api";
import type { HealthResponse } from "@/types";

interface TopBarProps {
  onMenuClick: () => void;
  onDataSeeded?: () => void;
}

export function TopBar({ onMenuClick, onDataSeeded }: TopBarProps) {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [seeding, setSeeding] = useState(false);
  const [seedMessage, setSeedMessage] = useState<string | null>(null);

  const fetchHealth = async () => {
    try {
      const data = await healthApi.get();
      setHealth(data);
    } catch {
      setHealth(null);
    }
  };

  useEffect(() => {
    fetchHealth();
  }, []);

  const handleSeed = async () => {
    setSeeding(true);
    setSeedMessage(null);
    try {
      const res = await feedbackApi.seed();
      setSeedMessage(res.message);
      onDataSeeded?.();
    } catch {
      setSeedMessage("Failed to load demo data. Check backend/DB connection.");
    } finally {
      setSeeding(false);
    }
  };

  const dbConnected = health?.database.status === "connected";
  const hindsightConfigured = health?.hindsight.status === "configured";

  return (
    <header className="flex h-16 shrink-0 items-center justify-between border-b bg-card px-4 lg:px-6">
      <div className="flex items-center gap-3">
        <button
          onClick={onMenuClick}
          className="rounded-md p-2 text-muted-foreground hover:bg-accent lg:hidden"
          aria-label="Open navigation"
        >
          <Menu className="h-5 w-5" />
        </button>

        <div className="hidden items-center gap-2 sm:flex">
          <Badge variant={dbConnected ? "success" : "warning"}>
            <Database className="mr-1 h-3 w-3" />
            MongoDB: {health?.database.status ?? "offline"}
          </Badge>
          <Badge variant={hindsightConfigured ? "default" : "warning"}>
            Hindsight: {health?.hindsight.status ?? "unknown"}
          </Badge>
        </div>
      </div>

      <div className="flex items-center gap-3">
        {seedMessage && (
          <span className="hidden text-xs text-muted-foreground md:inline">
            {seedMessage}
          </span>
        )}
        <Button variant="outline" size="sm" onClick={handleSeed} disabled={seeding}>
          {seeding ? (
            <RefreshCw className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Sparkles className="h-3.5 w-3.5" />
          )}
          Load Synthetic Demo Data
        </Button>
      </div>
    </header>
  );
}
