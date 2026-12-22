// Dates as a student reads them, in the browser's own time zone.

const DAY_MS = 86_400_000;
const time = new Intl.DateTimeFormat("en", {
  hour: "numeric",
  minute: "2-digit",
});
const weekday = new Intl.DateTimeFormat("en", { weekday: "short" });
const dayMonth = new Intl.DateTimeFormat("en", {
  weekday: "short",
  day: "numeric",
  month: "short",
});

function dayNumber(d: Date): number {
  return Math.round(
    new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime() / DAY_MS,
  );
}

/** Whole days from today to that date (negative = past). */
export function daysUntil(iso: string, now = new Date()): number {
  return dayNumber(new Date(iso)) - dayNumber(now);
}

/** "Today at 2:30 PM", "Tomorrow", "In 3 days (Fri)", "Fri, Jan 9", "2 days ago". */
export function dueLabel(
  iso: string,
  allDay: boolean,
  now = new Date(),
): string {
  const d = new Date(iso);
  const days = daysUntil(iso, now);
  const at = allDay ? "" : ` at ${time.format(d)}`;
  if (days === 0) return `Today${at}`;
  if (days === 1) return `Tomorrow${at}`;
  if (days === -1) return `Yesterday${at}`;
  if (days < 0) return `${-days} days ago`;
  if (days < 7) return `In ${days} days (${weekday.format(d)}${at})`;
  return `${dayMonth.format(d)}${at}`;
}

export type Urgency = "overdue" | "soon" | "later";

/** Overdue: its time has passed (an all-day item, once its day is over).
 * Soon: today, tomorrow or the day after. */
export function urgency(
  iso: string,
  allDay: boolean,
  now = new Date(),
): Urgency {
  const days = daysUntil(iso, now);
  const passed = allDay ? days < 0 : new Date(iso).getTime() < now.getTime();
  if (passed) return "overdue";
  return days <= 2 ? "soon" : "later";
}

const pad = (n: number) => String(n).padStart(2, "0");

/** From the form's date ("2026-12-24") and time ("14:30", or "" for all day)
 * to an ISO time the server can store. */
export function toIso(date: string, clock: string): string {
  const [y, m, d] = date.split("-").map(Number);
  const [hh, mm] = clock ? clock.split(":").map(Number) : [0, 0];
  return new Date(y, m - 1, d, hh, mm).toISOString();
}

/** The form's date and time for an ISO time (time "" when all day). */
export function fromIso(
  iso: string,
  allDay: boolean,
): { date: string; clock: string } {
  const d = new Date(iso);
  return {
    date: `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`,
    clock: allDay ? "" : `${pad(d.getHours())}:${pad(d.getMinutes())}`,
  };
}

/** Today's date for a date input. */
export function todayInput(now = new Date()): string {
  return fromIso(now.toISOString(), true).date;
}
