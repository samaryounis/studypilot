import type { StatsOverview } from "@/lib/api/types";
import { duration, longDay } from "@/lib/plans";
import { percent } from "@/lib/stats";

/** The range's totals as figures. */
export function KpiRow({ overview }: { overview: StatsOverview }) {
  const { timed_from, start } = overview;
  const timeNote =
    timed_from === null
      ? "Counted from your next study"
      : timed_from > start
        ? `Counted since ${longDay(timed_from)}`
        : "Active time only";
  const tiles = [
    { label: "Study time", value: duration(overview.minutes), note: timeNote },
    { label: "Questions answered", value: String(overview.questions) },
    {
      label: "Accuracy",
      value: percent(overview.accuracy),
      note: overview.questions ? "Average score" : "No answers yet",
    },
    { label: "Quizzes finished", value: String(overview.quizzes) },
    { label: "Mock exams", value: String(overview.exams) },
    { label: "Cards reviewed", value: String(overview.reviews) },
  ];
  return (
    <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
      {tiles.map((t) => (
        <div
          key={t.label}
          className="rounded-card bg-white px-4 py-3 shadow-[0_1px_2px_rgb(20_33_61/0.05)]"
        >
          <dt className="text-xs font-semibold text-stone-500">{t.label}</dt>
          <dd className="mt-1 text-2xl font-extrabold text-ink">{t.value}</dd>
          {t.note && <dd className="text-[11px] text-stone-500">{t.note}</dd>}
        </div>
      ))}
    </dl>
  );
}
