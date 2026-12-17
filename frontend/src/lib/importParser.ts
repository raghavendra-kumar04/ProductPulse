import type { FeedbackCreatePayload } from "@/types";

function splitCsvLine(line: string): string[] {
  const result: string[] = [];
  let current = "";
  let inQuotes = false;

  for (let i = 0; i < line.length; i++) {
    const char = line[i];
    if (char === '"') {
      if (inQuotes && line[i + 1] === '"') {
        current += '"';
        i++;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (char === "," && !inQuotes) {
      result.push(current.trim());
      current = "";
    } else {
      current += char;
    }
  }
  result.push(current.trim());
  return result;
}

function normalizeRecord(raw: Record<string, unknown>): FeedbackCreatePayload | null {
  const text =
    raw.raw_text ?? raw.text ?? raw.feedback ?? raw.review ?? raw.comment ?? raw.body;
  if (typeof text !== "string" || text.trim().length < 5) {
    return null;
  }
  const sourceVal = raw.source ?? raw.channel ?? "external_import";
  const segmentVal = raw.customer_segment ?? raw.segment ?? raw.plan ?? "smb";

  return {
    raw_text: text.trim().slice(0, 5000),
    source: String(sourceVal).trim().slice(0, 64) || "external_import",
    customer_segment: String(segmentVal).trim().slice(0, 64) || "smb",
  };
}

export function parseExternalFeedbackFile(
  filename: string,
  content: string
): FeedbackCreatePayload[] {
  const lower = filename.toLowerCase();

  if (lower.endsWith(".json")) {
    const parsed = JSON.parse(content);
    const arr = Array.isArray(parsed) ? parsed : parsed.items ?? [];
    if (!Array.isArray(arr)) {
      throw new Error("JSON must be an array of feedback objects.");
    }
    return arr
      .map((item) => normalizeRecord(item as Record<string, unknown>))
      .filter((item): item is FeedbackCreatePayload => item !== null)
      .slice(0, 50);
  }

  // CSV parsing
  const lines = content
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);
  if (lines.length === 0) return [];

  const firstCols = splitCsvLine(lines[0]).map((c) => c.toLowerCase());
  const hasHeader = firstCols.some((c) =>
    ["raw_text", "text", "feedback", "review", "comment", "body", "source"].includes(c)
  );

  const items: FeedbackCreatePayload[] = [];
  if (hasHeader) {
    for (let i = 1; i < lines.length; i++) {
      const cols = splitCsvLine(lines[i]);
      const obj: Record<string, unknown> = {};
      firstCols.forEach((h, idx) => {
        obj[h] = cols[idx] ?? "";
      });
      const norm = normalizeRecord(obj);
      if (norm) items.push(norm);
    }
  } else {
    // Plain 1-column CSV / line-by-line feedback
    for (const line of lines) {
      const cols = splitCsvLine(line);
      const norm = normalizeRecord({ raw_text: cols[0] });
      if (norm) items.push(norm);
    }
  }

  return items.slice(0, 50);
}
