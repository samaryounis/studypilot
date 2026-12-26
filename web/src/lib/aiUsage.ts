import type { AiUsagePerson } from "@/lib/api/types";

/** The periods the AI usage view offers. */
export const USAGE_PERIODS = [
  { days: 1, label: "Today" },
  { days: 7, label: "7 days" },
  { days: 30, label: "30 days" },
] as const;

export type UsageDays = (typeof USAGE_PERIODS)[number]["days"];

/** What each logged feature is, in the site's own words. */
const FEATURE_LABELS: Record<string, string> = {
  chat: "Tutor chat",
  ask: "Ask page",
  quiz_gen: "Writing questions",
  grade: "Grading answers",
  flashcards: "Flashcards",
  roadmap: "Roadmaps",
  summary: "Group summaries",
  paper: "Reading past papers",
  planner: "Planner in chat",
  embed: "Search & indexing",
};

export function featureLabel(feature: string): string {
  return FEATURE_LABELS[feature] ?? feature;
}

/** "Tutor chat 12 · Search & indexing 30": calls per feature, in the
 * server's order (most first). */
export function featureBreakdown(byFeature: Record<string, number>): string {
  return Object.entries(byFeature)
    .map(([feature, calls]) => `${featureLabel(feature)} ${calls}`)
    .join(" · ");
}

const COMPACT = new Intl.NumberFormat("en-US", {
  notation: "compact",
  maximumFractionDigits: 1,
});

/** 215, 2.5K, 1.2M. */
export function tokenCount(n: number): string {
  return COMPACT.format(n);
}

/** "$0.42", "<$0.01", or "—" when no price is set for the models used. */
export function usd(cost: number | null): string {
  if (cost === null) return "—";
  if (cost === 0) return "$0";
  if (cost < 0.01) return "<$0.01";
  return `$${cost.toFixed(2)}`;
}

/** Who a row is: their name, else their email. Work nobody asked for
 * (catching up after a restart) has no person. */
export function personLabel(
  person: Pick<AiUsagePerson, "user_id" | "name" | "email">,
): string {
  if (person.user_id === null) return "Background work";
  return person.name ?? person.email ?? "Unknown account";
}

/** "today", "in the last 7 days". */
export function periodText(days: number): string {
  return days === 1 ? "today" : `in the last ${days} days`;
}
