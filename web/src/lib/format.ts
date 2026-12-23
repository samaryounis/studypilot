// All display formatting lives here, so it is tested once and looks the same
// everywhere.

/** 0.456 -> "46%". Scores from the API are 0..1. */
export function percent(score: number | null | undefined): string {
  if (score == null || Number.isNaN(score)) return "–";
  const clamped = Math.min(1, Math.max(0, score));
  return `${Math.round(clamped * 100)}%`;
}

/** The points earned, for "7 of 10 correct". Skipped questions count as 0.
 * A half point (old short answers) shows as 6.5. */
export function points(scores: number[]): number {
  const sum = scores.reduce((a, b) => a + b, 0);
  return Math.round(sum * 10) / 10;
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

/** "Dec 21, 2026", or "Never" when there is no date. */
export function shortDate(iso: string | null | undefined): string {
  if (!iso) return "Never";
  return new Date(iso).toLocaleDateString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

/** "Dec 23, 2:30 PM": a moment, for lists of past exams. */
export function dateTime(iso: string): string {
  return new Date(iso).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

/** The message an admin sends a friend with their temporary password. */
export function accessMessage(
  siteUrl: string,
  email: string,
  password: string,
): string {
  return [
    "You now have access to StudyPilot.",
    `Site: ${siteUrl}`,
    `Email: ${email}`,
    `Temporary password: ${password}`,
    "After you sign in, change it from your account menu (Change password).",
  ].join("\n");
}

/** Time left on a quiz: "29:59", or "1:05:09" past an hour. Never negative. */
export function countdown(ms: number): string {
  const total = Math.max(0, Math.ceil(ms / 1000));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = String(total % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
}

/** When a timed quiz offers extra time: the last 5 minutes, or the last
 * quarter of a short quiz (but at least the last minute). */
export function isTimeLow(leftMs: number, limitSec: number): boolean {
  const threshold = Math.min(5 * 60, Math.max(60, limitSec / 4)) * 1000;
  return leftMs <= threshold;
}
