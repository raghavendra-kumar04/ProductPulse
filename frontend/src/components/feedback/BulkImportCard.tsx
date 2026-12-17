import { useRef, useState, type ChangeEvent, type DragEvent } from "react";
import {
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Loader2,
  UploadCloud,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { feedbackApi } from "@/lib/api";
import { parseExternalFeedbackFile } from "@/lib/importParser";
import { cn } from "@/lib/utils";
import type { FeedbackCreatePayload, FeedbackItem } from "@/types";

interface BulkImportCardProps {
  onImported: (newItems: FeedbackItem[]) => void;
}

const SAMPLE_CSV = [
  "source,customer_segment,raw_text",
  'app_review,smb,"Mobile dashboard takes 5 seconds to open after the latest update, but the new export button is super helpful."',
  'support_ticket,enterprise,"We need SAML SSO with Okta before we can onboard our remaining 150 team members."',
  'survey,free,"Onboarding checklist made setup effortless compared to our old tool!"',
].join("\n");

export function BulkImportCard({ onImported }: BulkImportCardProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [isDragging, setIsDragging] = useState(false);
  const [importItems, setImportItems] = useState<FeedbackCreatePayload[]>([]);
  const [fileName, setFileName] = useState<string | null>(null);
  const [fileSizeKb, setFileSizeKb] = useState<number | null>(null);
  const [importing, setImporting] = useState(false);
  const [statusMessage, setStatusMessage] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const processFile = async (file: File) => {
    setStatusMessage(null);
    const lower = file.name.toLowerCase();
    if (!lower.endsWith(".csv") && !lower.endsWith(".json")) {
      setImportItems([]);
      setFileName(file.name);
      setFileSizeKb(Math.max(1, Math.round(file.size / 1024)));
      setStatusMessage({
        type: "error",
        text: "Unsupported file type. Please upload a .csv or .json file.",
      });
      return;
    }

    try {
      const text = await file.text();
      const parsed = parseExternalFeedbackFile(file.name, text);
      setImportItems(parsed);
      setFileName(file.name);
      setFileSizeKb(Math.max(1, Math.round(file.size / 1024)));
      if (parsed.length === 0) {
        setStatusMessage({
          type: "error",
          text: "No valid feedback rows found (needs raw_text, text, review, or feedback).",
        });
      }
    } catch (err: unknown) {
      setImportItems([]);
      setFileName(file.name);
      setFileSizeKb(null);
      setStatusMessage({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to parse file.",
      });
    }
  };

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) processFile(file);
    e.target.value = "";
  };

  const handleDragOver = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    if (!isDragging) setIsDragging(true);
  };

  const handleDragLeave = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) processFile(file);
  };

  const handleClear = () => {
    setImportItems([]);
    setFileName(null);
    setFileSizeKb(null);
    setStatusMessage(null);
  };

  const handleBatchImport = async () => {
    if (importItems.length === 0) return;
    setImporting(true);
    setStatusMessage(null);
    try {
      const res = await feedbackApi.importBatch(importItems);
      onImported(res.items);
      setStatusMessage({
        type: res.failed_count > 0 && res.imported_count === 0 ? "error" : "success",
        text: `Processed ${res.imported_count} items with Groq ABSA & Hindsight (${res.failed_count} failed).`,
      });
      setImportItems([]);
      setFileName(null);
      setFileSizeKb(null);
    } catch (err: unknown) {
      setStatusMessage({
        type: "error",
        text: err instanceof Error ? err.message : "Batch import failed.",
      });
    } finally {
      setImporting(false);
    }
  };

  const handleDownloadSample = () => {
    const blob = new Blob([SAMPLE_CSV], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "productpulse_sample_feedback.csv";
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3 pb-3">
        <div>
          <CardTitle className="flex items-center gap-2">
            <UploadCloud className="h-4 w-4 text-primary" />
            Bulk Import External Data (CSV / JSON)
          </CardTitle>
          <CardDescription className="mt-1">
            Drag &amp; drop or browse a <code className="font-mono">.csv</code> or{" "}
            <code className="font-mono">.json</code> file (up to 50 rows per batch). Groq analyzes
            each row and retains it in Hindsight.
          </CardDescription>
        </div>
        <Button type="button" variant="outline" size="sm" onClick={handleDownloadSample}>
          <Download className="h-3.5 w-3.5" />
          Sample CSV
        </Button>
      </CardHeader>

      <CardContent className="space-y-4">
        <input
          ref={fileInputRef}
          type="file"
          accept=".csv,.json"
          onChange={handleFileChange}
          className="hidden"
        />

        <div
          role="button"
          tabIndex={0}
          onClick={() => fileInputRef.current?.click()}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              fileInputRef.current?.click();
            }
          }}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          className={cn(
            "flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors",
            isDragging
              ? "border-primary bg-primary/5"
              : "border-border bg-muted/20 hover:border-primary/60 hover:bg-muted/40"
          )}
        >
          <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-primary/10 text-primary">
            <UploadCloud className="h-5 w-5" />
          </div>
          <p className="text-sm font-medium text-foreground">
            {isDragging ? "Drop your file here" : "Drag & drop your CSV or JSON file here"}
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            or <span className="font-medium text-primary underline">click to browse</span> · accepts{" "}
            <code className="font-mono">raw_text</code>, <code className="font-mono">text</code>,{" "}
            <code className="font-mono">review</code>, or <code className="font-mono">feedback</code>
          </p>
        </div>

        {fileName && importItems.length > 0 && (
          <div className="rounded-lg border bg-card p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <FileSpreadsheet className="h-4 w-4 text-primary" />
                <span className="text-sm font-medium">{fileName}</span>
                {fileSizeKb !== null && (
                  <span className="text-xs text-muted-foreground">({fileSizeKb} KB)</span>
                )}
                <Badge variant="default">{importItems.length} rows ready</Badge>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={handleClear}
                  disabled={importing}
                >
                  <X className="h-3.5 w-3.5" />
                  Clear
                </Button>
                <Button type="button" size="sm" onClick={handleBatchImport} disabled={importing}>
                  {importing ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      Processing {importItems.length} items...
                    </>
                  ) : (
                    `Process & Retain ${importItems.length} Items`
                  )}
                </Button>
              </div>
            </div>

            <div className="space-y-1.5 border-t pt-2.5">
              <p className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
                Preview (first {Math.min(3, importItems.length)} rows)
              </p>
              {importItems.slice(0, 3).map((row, idx) => (
                <div
                  key={idx}
                  className="flex items-center justify-between gap-3 rounded-md bg-muted/40 px-3 py-1.5 text-xs"
                >
                  <span className="truncate text-foreground">{row.raw_text}</span>
                  <div className="flex shrink-0 items-center gap-1.5">
                    <Badge variant="outline" className="text-[10px]">
                      {row.source}
                    </Badge>
                    <Badge variant="secondary" className="text-[10px]">
                      {row.customer_segment}
                    </Badge>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {statusMessage && (
          <div
            className={cn(
              "flex items-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium",
              statusMessage.type === "success"
                ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                : "border-rose-200 bg-rose-50 text-rose-800"
            )}
          >
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{statusMessage.text}</span>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
