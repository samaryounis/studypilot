// All display formatting lives here, so it is tested once and looks the same
// everywhere.

/** 0.456 -> "46%". Scores from the API are 0..1. */
export function percent(score: number | null | undefined): string {
  if (score == null || Number.isNaN(score)) return "–";
  const clamped = Math.min(1, Math.max(0, score));
  return `${Math.round(clamped * 100)}%`;
}

/** "slide 4" or "slides 4–6". */
export function pageLabel(start: number, end?: number | null): string {
  return end && end !== start ? `slides ${start}–${end}` : `slide ${start}`;
}

const STATUS_LABELS: Record<string, string> = {
  uploaded: "Waiting",
  parsing: "Reading",
  embedding: "Indexing",
  ready: "Ready",
  failed: "Failed",
};

export function materialStatusLabel(status: string): string {
  return STATUS_LABELS[status] ?? status;
}

export function isMaterialBusy(status: string): boolean {
  return status !== "ready" && status !== "failed";
}

const VERDICT_LABELS = {
  correct: "Correct",
  partially_correct: "Partly correct",
  wrong: "Not quite",
} as const;

export function verdictLabel(verdict: keyof typeof VERDICT_LABELS): string {
  return VERDICT_LABELS[verdict];
}

/** 2.5 MB style sizes for the upload box. */
export function fileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
