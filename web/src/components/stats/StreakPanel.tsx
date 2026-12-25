"use client";

import { FlameIcon } from "@/components/progress/FlameIcon";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { useStreak } from "@/hooks/useProgress";
import { useStudyDays } from "@/hooks/useStats";
import { addDays } from "@/lib/plans";
import {
  HEATMAP_WEEKS,
  daySummary,
  heatmapWeeks,
  shortDay,
  todayHint,
} from "@/lib/stats";
import { ActivityHeatmap } from "./ActivityHeatmap";
import { ChartCard, StatsTable } from "./ChartCard";

/** The streak (all courses), the longest one, and the last 26 weeks of study days. */
export function StreakPanel({ today }: { today: string }) {
  const streak = useStreak();
  const first = heatmapWeeks(today)[0][0] ?? addDays(today, -7 * HEATMAP_WEEKS);
  const days = useStudyDays(first, today);

  if (streak.isError || days.isError)
    return <ErrorNote error={streak.error ?? days.error} />;
  if (!streak.data || !days.data) return <Loading />;
  const { current, longest, today_done, today: done } = streak.data;
  const studied = days.data.filter((d) => d.qualifying).length;
  const active = days.data.filter((d) => daySummary(d) !== "Nothing").reverse();

  return (
    <ChartCard
      title="Your streak"
      note="A study day: finish a quiz or mock exam, review 10 cards, or study for 10 minutes. Today counts until midnight."
      table={
        <StatsTable
          head={["Day", "Study day", "What you did"]}
          rows={active.map((d) => [
            shortDay(d.date, today),
            d.qualifying ? "Yes" : "No",
            daySummary(d),
          ])}
          empty="No study in the last 26 weeks yet."
        />
      }
    >
      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[15rem_minmax(0,1fr)]">
        <div className="space-y-3">
          <div className="flex items-end gap-2">
            <span className="mb-2 text-brand-500">
              <FlameIcon size={30} />
            </span>
            <span className="text-[56px] font-extrabold leading-none text-ink">
              {current}
            </span>
            <span className="mb-1.5 text-sm font-semibold text-stone-600">
              {current === 1 ? "day" : "days"} in a row
            </span>
          </div>
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <div className="rounded-xl bg-stone-50 px-3 py-2">
              <dt className="text-xs text-stone-500">Longest</dt>
              <dd className="font-bold text-ink">
                {longest} {longest === 1 ? "day" : "days"}
              </dd>
            </div>
            <div className="rounded-xl bg-stone-50 px-3 py-2">
              <dt className="text-xs text-stone-500">Last 26 weeks</dt>
              <dd className="font-bold text-ink">
                {studied} {studied === 1 ? "day" : "days"}
              </dd>
            </div>
          </dl>
          <p className="rounded-xl bg-brand-50 px-3 py-2 text-xs text-stone-700">
            {todayHint(done, today_done, current)}
          </p>
        </div>
        <ActivityHeatmap days={days.data} today={today} />
      </div>
    </ChartCard>
  );
}
