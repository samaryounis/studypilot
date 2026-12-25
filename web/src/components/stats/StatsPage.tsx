"use client";

import { useState } from "react";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { useMe } from "@/hooks/useAdmin";
import { useStats } from "@/hooks/useStats";
import {
  DEFAULT_RANGE,
  rangeFor,
  todayString,
  type RangeDays,
} from "@/lib/stats";
import { AccuracyChart } from "./AccuracyChart";
import { KpiRow } from "./KpiRow";
import { MasteryCard } from "./MasteryCard";
import { MinutesChart } from "./MinutesChart";
import { StatsFilters } from "./StatsFilters";
import { StreakPanel } from "./StreakPanel";
import { TypeAccuracyCard } from "./TypeAccuracyCard";
import { WeakTopicsList } from "./WeakTopicsList";

/** The streak, then everything the course and day filters pick. */
export function StatsPage() {
  const [today] = useState(todayString);
  const [courseId, setCourseId] = useState("");
  const [days, setDays] = useState<RangeDays>(DEFAULT_RANGE);
  const range = { ...rangeFor(days, today), courseId: courseId || null };
  const { activity, overview } = useStats(range);
  const me = useMe();
  const refreshing = activity.isPlaceholderData || overview.isPlaceholderData;

  return (
    <div className="mx-auto w-full max-w-6xl space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink">
          Your stats
        </h1>
        <p className="text-sm text-stone-600">
          How much you study, how well you answer, and what to practice next.
        </p>
      </div>

      <StreakPanel today={today} />

      <StatsFilters
        courseId={courseId}
        onCourse={setCourseId}
        days={days}
        onDays={setDays}
      />

      {activity.isError || overview.isError ? (
        <ErrorNote error={activity.error ?? overview.error} />
      ) : !activity.data || !overview.data ? (
        <Loading />
      ) : (
        <div
          className={
            refreshing
              ? "space-y-5 opacity-60 transition-opacity"
              : "space-y-5 transition-opacity"
          }
        >
          <KpiRow overview={overview.data} />
          <div className="grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-2">
            <MinutesChart
              days={activity.data}
              goal={me.data?.daily_goal_minutes ?? 0}
              timedFrom={overview.data.timed_from}
              today={today}
            />
            <AccuracyChart days={activity.data} today={today} />
          </div>
          <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 lg:grid-cols-2">
            <MasteryCard
              rows={overview.data.mastery}
              byTopic={Boolean(courseId)}
            />
            <div className="space-y-5">
              <WeakTopicsList courseId={courseId || null} />
              <TypeAccuracyCard types={overview.data.by_type} />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
