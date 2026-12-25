"use client";

import { useState } from "react";
import { useDeletePlan, useRegeneratePlan } from "@/hooks/usePlan";
import type { PlanDay, StudyPlan } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import {
  addDays,
  behindText,
  canSkipToday,
  dayLabel,
  daysLeftLabel,
  donePercent,
  duration,
  lastPlanDay,
  longDay,
  readWeek,
  splitDays,
  weekDraft,
  type WeekDraft,
} from "@/lib/plans";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ErrorNote } from "@/components/ui/Feedback";
import { PlanItemRow } from "./PlanItemRow";
import { WeekMinutesInput } from "./WeekMinutesInput";

/** The plan, day by day: today, then the days to come. Earlier days fold
 * away; what she missed there is what "Regenerate from today" plans again. */
export function PlanCalendar({
  courseId,
  plan,
  onNewPlan,
}: {
  courseId: string;
  plan: StudyPlan;
  onNewPlan: () => void;
}) {
  const regenerate = useRegeneratePlan(courseId);
  const remove = useDeletePlan(courseId);
  const [week, setWeek] = useState<WeekDraft | null>(null); // open: changing study time
  const [showPast, setShowPast] = useState(false);
  const { past, today, upcoming } = splitDays(plan);
  const passed = plan.days_left <= 0;
  const behind = plan.behind_items > 0;
  const busy = regenerate.isPending || remove.isPending;
  const todayLeft = today?.items.some((i) => !i.done) ?? false;
  const minutes = week ? readWeek(week) : null;

  const remake = (body: { from_date?: string } = {}) =>
    regenerate.mutate({ planId: plan.id, ...body });

  return (
    <div className="max-w-2xl space-y-5">
      <div className="space-y-2">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-lg font-extrabold tracking-[-0.01em] text-ink">
              Exam on {longDay(plan.exam_date)}
            </h2>
            <p className="text-sm text-stone-500">
              {daysLeftLabel(plan.days_left)} · {duration(plan.done_minutes)} of{" "}
              {duration(plan.total_minutes)} done
            </p>
          </div>
          {!passed && (
            <Badge tone={behind ? "partial" : "good"}>
              {behind ? "Behind" : "On track"}
            </Badge>
          )}
        </div>
        <div
          className="h-2 overflow-hidden rounded-full bg-stone-100"
          role="progressbar"
          aria-label="Plan done"
          aria-valuenow={donePercent(plan)}
          aria-valuemin={0}
          aria-valuemax={100}
        >
          <div
            className="h-full rounded-full bg-emerald-500 transition-[width]"
            style={{ width: `${donePercent(plan)}%` }}
          />
        </div>
      </div>

      <p className="rounded-xl bg-brand-50/60 px-4 py-3 text-sm leading-relaxed text-stone-700">
        {plan.overview_text}
      </p>

      {passed ? (
        <div className="rounded-xl border border-stone-200 p-4">
          <p className="text-sm font-semibold text-ink">
            {plan.days_left === 0
              ? "Your exam is today. Good luck!"
              : "This exam has passed."}
          </p>
          <p className="mt-1 text-sm text-stone-600">
            Make a plan for your next exam in this course when you&apos;re
            ready.
          </p>
          <Button size="sm" className="mt-3" onClick={onNewPlan}>
            Plan for your next exam
          </Button>
        </div>
      ) : behind ? (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-semibold text-amber-900">
            {behindText(plan)}
          </p>
          <p className="mt-1 text-sm text-amber-900/80">
            Regenerate from today to spread them over the days left, with your
            latest quiz scores. What you ticked stays.
          </p>
          <Button
            size="sm"
            className="mt-3"
            disabled={busy}
            onClick={() => remake()}
          >
            {regenerate.isPending ? "Planning…" : "Regenerate from today"}
          </Button>
        </div>
      ) : null}

      {!passed && (
        <div className="flex flex-wrap gap-2">
          {!behind && (
            <Button
              variant="secondary"
              size="sm"
              disabled={busy}
              onClick={() => remake()}
              title="Plan what's left again, with your latest quiz scores"
            >
              {regenerate.isPending ? "Planning…" : "Regenerate from today"}
            </Button>
          )}
          {todayLeft && canSkipToday(plan) && (
            <Button
              variant="secondary"
              size="sm"
              disabled={busy}
              onClick={() =>
                window.confirm(
                  "Skip today? What's left today moves to the days after.",
                ) && remake({ from_date: addDays(plan.today, 1) })
              }
            >
              Skip today
            </Button>
          )}
          <Button
            variant="secondary"
            size="sm"
            disabled={busy}
            onClick={() =>
              setWeek((open) =>
                open ? null : weekDraft(plan.minutes_by_weekday),
              )
            }
            aria-expanded={week !== null}
          >
            Change study time
          </Button>
          <Button variant="ghost" size="sm" disabled={busy} onClick={onNewPlan}>
            Plan for another exam
          </Button>
          <Button
            variant="ghost"
            size="sm"
            disabled={busy}
            onClick={() =>
              window.confirm("Delete this plan?") && remove.mutate(plan.id)
            }
          >
            Delete plan
          </Button>
        </div>
      )}

      {week && (
        <form
          className="space-y-3 rounded-xl border border-stone-200 p-4"
          onSubmit={(e) => {
            e.preventDefault();
            if (minutes && typeof minutes !== "string")
              regenerate.mutate(
                { planId: plan.id, minutes_by_weekday: minutes },
                { onSuccess: () => setWeek(null) },
              );
          }}
        >
          <WeekMinutesInput value={week} onChange={setWeek} />
          <div className="flex flex-wrap gap-2">
            <Button
              type="submit"
              size="sm"
              disabled={busy || typeof minutes === "string"}
            >
              {regenerate.isPending ? "Planning…" : "Save and plan again"}
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setWeek(null)}
            >
              Cancel
            </Button>
          </div>
        </form>
      )}
      <ErrorNote error={regenerate.error ?? remove.error} />

      <div className="space-y-3">
        {today ? (
          <Day courseId={courseId} plan={plan} day={today} />
        ) : (
          !passed && (
            <p className="rounded-xl border border-dashed border-stone-200 px-4 py-3 text-sm text-stone-500">
              Nothing planned today.
            </p>
          )
        )}
        {upcoming.map((day) => (
          <Day key={day.date} courseId={courseId} plan={plan} day={day} />
        ))}
        {past.length > 0 && (
          <button
            type="button"
            onClick={() => setShowPast((v) => !v)}
            aria-expanded={showPast}
            className="text-sm font-bold text-brand-700 hover:underline"
          >
            {showPast
              ? "Hide earlier days"
              : `Show earlier days (${past.length})`}
          </button>
        )}
        {showPast &&
          [...past]
            .reverse()
            .map((day) => (
              <Day key={day.date} courseId={courseId} plan={plan} day={day} />
            ))}
      </div>
    </div>
  );
}

function Day({
  courseId,
  plan,
  day,
}: {
  courseId: string;
  plan: StudyPlan;
  day: PlanDay;
}) {
  const label = dayLabel(day.date, plan.today);
  const isToday = day.date === plan.today;
  return (
    <section
      aria-label={label}
      className={cn(
        "rounded-xl border px-4 py-3",
        isToday ? "border-brand-200 bg-brand-50/30" : "border-stone-200",
        day.date < plan.today && "bg-stone-50/60",
      )}
    >
      <h3 className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
        <span className="font-extrabold text-ink">
          {label}
          {label !== longDay(day.date) && (
            <span className="font-semibold text-stone-500">
              {" "}
              · {longDay(day.date)}
            </span>
          )}
        </span>
        <span className="text-xs font-semibold text-stone-500">
          {day.done_minutes > 0 && day.done_minutes < day.minutes
            ? `${duration(day.done_minutes)} of ${duration(day.minutes)} done`
            : day.done_minutes > 0
              ? `All done · ${duration(day.minutes)}`
              : duration(day.minutes)}
        </span>
      </h3>
      <ul className="divide-y divide-stone-100">
        {day.items.map((item) => (
          <PlanItemRow
            key={item.id}
            courseId={courseId}
            item={item}
            today={plan.today}
            lastDay={lastPlanDay(plan)}
          />
        ))}
      </ul>
    </section>
  );
}
