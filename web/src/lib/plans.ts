// Study plans as the page shows them. A plan's dates ("2027-01-14") are the
// student's own days, so they are read as local dates, never as UTC times.

import type {
  PlanDay,
  PlanItem,
  PlannerEvent,
  StudyPlan,
  WeekMinutes,
} from "@/lib/api/types";
import { fromIso } from "@/lib/when";

/** The week as students in Egypt live it: Saturday to Friday. */
export const WEEKDAYS = [
  "sat",
  "sun",
  "mon",
  "tue",
  "wed",
  "thu",
  "fri",
] as const;
export type Weekday = (typeof WEEKDAYS)[number];
export const WEEKDAY_NAMES: Record<Weekday, string> = {
  sat: "Sat",
  sun: "Sun",
  mon: "Mon",
  tue: "Tue",
  wed: "Wed",
  thu: "Thu",
  fri: "Fri",
};
export const MAX_DAY_MINUTES = 720;
export const MAX_PLAN_DAYS = 180;

const DAY_MS = 86_400_000;
const pad = (n: number) => String(n).padStart(2, "0");
const LONG_DAY = new Intl.DateTimeFormat("en", {
  weekday: "short",
  month: "short",
  day: "numeric",
});

/** A plan date as a local date, at midnight. */
export function localDate(day: string): Date {
  const [y, m, d] = day.split("-").map(Number);
  return new Date(y, m - 1, d);
}

function dayString(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export function addDays(day: string, n: number): string {
  const d = localDate(day);
  d.setDate(d.getDate() + n);
  return dayString(d);
}

/** Whole days from `from` to `to` (rounded, so a clock change can't shift it). */
export function daysBetween(from: string, to: string): number {
  return Math.round(
    (localDate(to).getTime() - localDate(from).getTime()) / DAY_MS,
  );
}

/** "Thu, Jan 14". */
export function longDay(day: string): string {
  return LONG_DAY.format(localDate(day));
}

/** "Today", "Tomorrow", "Yesterday", or "Thu, Jan 14". */
export function dayLabel(day: string, today: string): string {
  const n = daysBetween(today, day);
  if (n === 0) return "Today";
  if (n === 1) return "Tomorrow";
  if (n === -1) return "Yesterday";
  return longDay(day);
}

/** "10 days left", "Exam tomorrow", "Exam today", "Exam passed". */
export function daysLeftLabel(daysLeft: number): string {
  if (daysLeft < 0) return "Exam passed";
  if (daysLeft === 0) return "Exam today";
  if (daysLeft === 1) return "Exam tomorrow";
  return `${daysLeft} days left`;
}

/** "45 min", "1 h", "1 h 30 min". */
export function duration(minutes: number): string {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (h === 0) return `${m} min`;
  return m === 0 ? `${h} h` : `${h} h ${m} min`;
}

/** The form's minutes, as typed. */
export type WeekDraft = Record<Weekday, string>;

/** The same minutes every day (the daily goal), or a plan's week. */
export function weekDraft(week: WeekMinutes | number): WeekDraft {
  const minutes = (day: Weekday) =>
    typeof week === "number" ? week : (week[day] ?? 0);
  return Object.fromEntries(
    WEEKDAYS.map((day) => [day, String(minutes(day))]),
  ) as WeekDraft;
}

/** The minutes, or what's wrong with them. An empty box counts as 0. */
export function readWeek(draft: WeekDraft): WeekMinutes | string {
  const week = {} as Record<Weekday, number>;
  for (const day of WEEKDAYS) {
    const text = draft[day].trim();
    const n = text === "" ? 0 : Number(text);
    if (!Number.isInteger(n) || n < 0 || n > MAX_DAY_MINUTES)
      return `Use whole minutes from 0 to ${MAX_DAY_MINUTES} for ${WEEKDAY_NAMES[day]}.`;
    week[day] = n;
  }
  if (!WEEKDAYS.some((day) => week[day] > 0))
    return "Give at least one day some study time.";
  return week;
}

export function weekTotal(week: WeekMinutes): number {
  return WEEKDAYS.reduce((sum, day) => sum + (week[day] ?? 0), 0);
}

/** What's wrong with an exam date typed in the form, or null. */
export function examDateProblem(day: string, today: string): string | null {
  if (!day) return "Pick the exam's date.";
  if (day <= today) return "Pick a date after today.";
  if (daysBetween(today, day) > MAX_PLAN_DAYS)
    return `Pick a date within the next ${MAX_PLAN_DAYS} days.`;
  return null;
}

export type ExamChoice = { id: string; title: string; date: string };

const EXAM_TYPES = new Set<PlannerEvent["type"]>(["exam", "quiz"]);

/** The student's coming exams and quizzes for this course (or for no
 * course): the ones a plan can be made for, the nearest first. */
export function examChoices(
  events: PlannerEvent[],
  courseId: string,
  today: string,
): ExamChoice[] {
  return events
    .filter(
      (e) =>
        EXAM_TYPES.has(e.type) &&
        !e.done &&
        (e.course_id === courseId || e.course_id === null),
    )
    .map((e) => ({ event: e, date: fromIso(e.starts_at, true).date }))
    .filter(({ date }) => examDateProblem(date, today) === null)
    .sort(
      (a, b) =>
        new Date(a.event.starts_at).getTime() -
        new Date(b.event.starts_at).getTime(),
    )
    .map(({ event, date }) => ({ id: event.id, title: event.title, date }));
}

const KIND_LABELS: Record<PlanItem["type"], string> = {
  learn: "Study",
  review: "Review",
  mock_exam: "Mock exam",
};

/** "Study", "Review", "Final review" (the light one before the exam), "Mock exam". */
export function kindLabel(item: PlanItem): string {
  return item.type === "review" && item.final
    ? "Final review"
    : KIND_LABELS[item.type];
}

/** "Linked Lists", or "Linked Lists (part 2 of 3)". */
export function itemTitle(item: PlanItem): string {
  return item.part && item.parts
    ? `${item.title} (part ${item.part} of ${item.parts})`
    : item.title;
}

export type PlanLink = { label: string; href: string };

/** Where to do an item: the topic's slides and a quiz on them (the quiz
 * first for a review); the Exam tab for the mock exam. None once the
 * topic is gone from the course. */
export function itemLinks(courseId: string, item: PlanItem): PlanLink[] {
  if (item.type === "mock_exam")
    return [
      { label: "Set up the exam", href: `/courses/${courseId}?tab=exam` },
    ];
  if (!item.material_id || item.page_from == null) return [];
  const to = item.page_to ?? item.page_from;
  const slides = {
    label: "Open slides",
    href: `/materials/${item.material_id}?page=${item.page_from}&to=${to}`,
  };
  const quiz = {
    label: "Quiz me",
    href: `/courses/${courseId}?tab=quiz&material=${item.material_id}&from=${item.page_from}&to=${to}`,
  };
  return item.type === "learn" ? [slides, quiz] : [quiz, slides];
}

/** The plan's days before today, today, and the days after. */
export function splitDays(plan: StudyPlan): {
  past: PlanDay[];
  today: PlanDay | null;
  upcoming: PlanDay[];
} {
  return {
    past: plan.days.filter((d) => d.date < plan.today),
    today: plan.days.find((d) => d.date === plan.today) ?? null,
    upcoming: plan.days.filter((d) => d.date > plan.today),
  };
}

/** Share of the plan's minutes ticked, 0 to 100. */
export function donePercent(plan: {
  total_minutes: number;
  done_minutes: number;
}): number {
  if (plan.total_minutes <= 0) return 0;
  return Math.round((100 * plan.done_minutes) / plan.total_minutes);
}

/** The last day an item can move to: the day before the exam. */
export function lastPlanDay(plan: { exam_date: string }): string {
  return addDays(plan.exam_date, -1);
}

/** "Skip today" plans the rest from tomorrow, so tomorrow must come before
 * the exam. */
export function canSkipToday(plan: StudyPlan): boolean {
  return addDays(plan.today, 1) < plan.exam_date;
}

/** "2 items (25 min) from earlier days aren't ticked." */
export function behindText(plan: {
  behind_items: number;
  behind_minutes: number;
}): string {
  const items =
    plan.behind_items === 1 ? "1 item" : `${plan.behind_items} items`;
  const verb = plan.behind_items === 1 ? "isn't" : "aren't";
  return `${items} (${duration(plan.behind_minutes)}) from earlier days ${verb} ticked.`;
}
