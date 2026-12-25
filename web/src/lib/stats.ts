// Pure helpers for the Stats page: date ranges, the heatmap's weeks, labels.
// Days are "YYYY-MM-DD" strings in the student's own timezone, as the API
// sends them.

import type { ActivityDay, TodayCounts, WeakTopic } from "@/lib/api/types";
import { addDays, duration, localDate } from "@/lib/plans";

export const RANGES = [7, 30, 90] as const;
export type RangeDays = (typeof RANGES)[number];
export const DEFAULT_RANGE: RangeDays = 30;
export const HEATMAP_WEEKS = 26;

// The streak rule (spec §5.6), as the backend counts it.
export const DAY_MINUTES = 10;
export const DAY_REVIEWS = 10;

export const TYPE_NAMES: Record<string, string> = {
  mcq: "Multiple choice",
  true_false: "True or false",
  short: "Short answer",
  multi: "Multiple answers",
};

/** Today in the browser's timezone, as "YYYY-MM-DD". */
export function todayString(now = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

export function rangeFor(
  days: number,
  today: string,
): { from: string; to: string } {
  return { from: addDays(today, -(days - 1)), to: today };
}

/**
 * The heatmap's columns: weeks from Saturday to Friday (the Egyptian week),
 * the last one being this week. Days after today are null.
 */
export function heatmapWeeks(
  today: string,
  weeks = HEATMAP_WEEKS,
): (string | null)[][] {
  const sinceSaturday = (localDate(today).getDay() + 1) % 7;
  const first = addDays(today, -sinceSaturday - 7 * (weeks - 1));
  return Array.from({ length: weeks }, (_, w) =>
    Array.from({ length: 7 }, (_, d) => {
      const day = addDays(first, 7 * w + d);
      return day > today ? null : day;
    }),
  );
}

/**
 * "Dec" over the first week of each month, where there is room for it: a
 * month that starts less than 3 weeks after the last label goes unlabelled
 * (so the first column's month gives way to the next one).
 */
export function monthLabels(weeks: (string | null)[][]): (string | null)[] {
  const labels: (string | null)[] = weeks.map(() => null);
  let last = "";
  let lastAt = -Infinity;
  weeks.forEach((week, i) => {
    const start = week[0];
    if (!start) return;
    const month = localDate(start).toLocaleDateString("en", { month: "short" });
    if (month === last) return;
    last = month;
    if (i - lastAt < 3) labels[lastAt] = null; // too close: the newer month wins
    labels[i] = month;
    lastAt = i;
  });
  return labels;
}

/** 0 nothing, 1 some study but not a study day, 2 a study day. */
export type DayLevel = 0 | 1 | 2;

export function dayLevel(day: ActivityDay | undefined): DayLevel {
  if (!day) return 0;
  if (day.qualifying) return 2;
  const did =
    (day.minutes ?? 0) > 0 ||
    day.questions > 0 ||
    day.quizzes > 0 ||
    day.reviews > 0;
  return did ? 1 : 0;
}

export function percent(value: number | null | undefined): string {
  return value === null || value === undefined
    ? "–"
    : `${Math.round(value * 100)}%`;
}

function plural(n: number, one: string, many = `${one}s`): string {
  return `${n} ${n === 1 ? one : many}`;
}

/** What a day held, for its tooltip and the table: "25 min · 12 answers (80%)". */
export function daySummary(day: ActivityDay): string {
  const parts: string[] = [];
  if (day.minutes) parts.push(duration(day.minutes));
  if (day.questions)
    parts.push(`${plural(day.questions, "answer")} (${percent(day.accuracy)})`);
  if (day.quizzes) parts.push(plural(day.quizzes, "quiz", "quizzes"));
  if (day.reviews) parts.push(plural(day.reviews, "card") + " reviewed");
  return parts.length ? parts.join(" · ") : "Nothing";
}

/** "Thu, Dec 3" (with the year when it isn't this year). */
export function shortDay(day: string, today: string): string {
  const options: Intl.DateTimeFormatOptions = {
    weekday: "short",
    month: "short",
    day: "numeric",
  };
  if (day.slice(0, 4) !== today.slice(0, 4)) options.year = "numeric";
  return localDate(day).toLocaleDateString("en", options);
}

/** What is left today to keep the streak, in words. */
export function todayHint(
  today: TodayCounts,
  done: boolean,
  current: number,
): string {
  if (done) return "Done for today. See you tomorrow!";
  const minutes = Math.max(1, DAY_MINUTES - today.minutes);
  const reviews = Math.max(1, DAY_REVIEWS - today.reviews);
  const ways = `study ${minutes} more min, finish a quiz, or review ${reviews} more cards`;
  return current > 0
    ? `To keep it going today: ${ways}.`
    : `To start one: ${ways}.`;
}

/** The quiz setup of the course, with the topic's slides picked. */
export function practiceLink(topic: WeakTopic): string {
  const q = new URLSearchParams({
    tab: "quiz",
    material: topic.material_id,
    from: String(topic.page_from),
    to: String(topic.page_to),
  });
  return `/courses/${topic.course_id}?${q.toString()}`;
}

/** Why a topic is on the weak list, in words. */
export function weakReason(topic: WeakTopic): string {
  const parts = [];
  if (topic.mastery !== null) parts.push(`Mastery ${percent(topic.mastery)}`);
  if (topic.recent_errors) {
    parts.push(`${plural(topic.recent_errors, "mistake")} in the last 2 weeks`);
  }
  return parts.join(" · ");
}
