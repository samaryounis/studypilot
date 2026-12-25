"use client";

import { useState } from "react";
import { useMe } from "@/hooks/useAdmin";
import { useCreatePlan } from "@/hooks/usePlan";
import { useEvents } from "@/hooks/usePlanner";
import { useRoadmap } from "@/hooks/useRoadmap";
import type { StudyPlan } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import {
  addDays,
  daysBetween,
  examChoices,
  examDateProblem,
  longDay,
  MAX_PLAN_DAYS,
  readWeek,
  weekDraft,
  type WeekDraft,
} from "@/lib/plans";
import { todayInput } from "@/lib/when";
import { Button } from "@/components/ui/Button";
import { Card, CardTitle } from "@/components/ui/Card";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { Input } from "@/components/ui/Field";
import { WeekMinutesInput } from "./WeekMinutesInput";

const A_DATE = "date"; // the "Another date" choice
const DEFAULT_MINUTES = 60;

const inDays = (n: number) => (n === 1 ? "tomorrow" : `in ${n} days`);

/** The exam (one of her exams or quizzes in the planner, or a date) and the
 * minutes she can study on each day of the week. A new plan replaces the
 * course's current one. */
export function PlanForm({
  courseId,
  replacing,
  onCancel,
  onDone,
}: {
  courseId: string;
  replacing?: StudyPlan;
  onCancel?: () => void;
  onDone?: () => void;
}) {
  const me = useMe();
  const roadmap = useRoadmap(courseId);
  const [from] = useState(() => new Date().toISOString()); // fixed for this visit
  const events = useEvents({ from });
  const create = useCreatePlan(courseId);
  const [today] = useState(todayInput);
  const [choice, setChoice] = useState<string | null>(null); // null: the nearest exam
  const [date, setDate] = useState("");
  const [draft, setDraft] = useState<WeekDraft | null>(null); // null: her daily goal

  if (roadmap.isPending || events.isPending) return <Loading />;
  const topics = roadmap.data?.topics.length ?? 0;
  if (topics === 0)
    return (
      <p className="max-w-xl text-sm text-stone-600">
        {roadmap.data?.building
          ? "Your files are still being organized into topics. The plan is made from them, so it can be made once they're ready."
          : "Upload a file in Materials first: the plan is made from the course's roadmap, and shows it once it's ready."}
      </p>
    );

  const choices = examChoices(events.data ?? [], courseId, today);
  const picked = choice ?? choices[0]?.id ?? A_DATE;
  const week =
    draft ??
    weekDraft(
      replacing?.minutes_by_weekday ??
        me.data?.daily_goal_minutes ??
        DEFAULT_MINUTES,
    );
  const minutes = readWeek(week);
  const dateProblem = picked === A_DATE ? examDateProblem(date, today) : null;

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (typeof minutes === "string" || dateProblem) return;
    const exam =
      picked === A_DATE ? { exam_date: date } : { exam_event_id: picked };
    create.mutate(
      { course_id: courseId, minutes_by_weekday: minutes, ...exam },
      { onSuccess: () => onDone?.() },
    );
  }

  return (
    <Card className="max-w-2xl p-0 shadow-none">
      <CardTitle>
        {replacing ? "Plan for another exam" : "Make a study plan"}
      </CardTitle>
      <p className="mt-1 text-sm text-stone-500">
        A day-by-day plan until your exam, from this course&apos;s roadmap.
        Weaker topics get more time, studied topics come back for short reviews,
        and the last days hold a mock exam and a light review.
      </p>
      <form onSubmit={onSubmit} className="mt-4 space-y-5">
        <fieldset>
          <legend className="mb-1 text-xs font-semibold text-stone-600">
            Your exam
          </legend>
          <div className="divide-y divide-stone-100 rounded-lg border border-stone-200">
            {choices.map((c) => (
              <label
                key={c.id}
                className="flex cursor-pointer items-center gap-3 px-3 py-2.5 text-sm hover:bg-stone-50"
              >
                <input
                  type="radio"
                  name="exam"
                  checked={picked === c.id}
                  onChange={() => setChoice(c.id)}
                  className="size-4 accent-brand-600"
                />
                <span
                  className="min-w-0 flex-1 break-words font-semibold text-ink"
                  dir="auto"
                >
                  {c.title}
                </span>
                <span className="shrink-0 text-xs text-stone-500">
                  {longDay(c.date)} · {inDays(daysBetween(today, c.date))}
                </span>
              </label>
            ))}
            <label className="flex cursor-pointer flex-wrap items-center gap-3 px-3 py-2.5 text-sm hover:bg-stone-50">
              <input
                type="radio"
                name="exam"
                checked={picked === A_DATE}
                onChange={() => setChoice(A_DATE)}
                className="size-4 accent-brand-600"
              />
              <span className="font-semibold text-ink">
                {choices.length ? "Another date" : "Exam date"}
              </span>
              <Input
                type="date"
                min={addDays(today, 1)}
                max={addDays(today, MAX_PLAN_DAYS)}
                value={date}
                onChange={(e) => {
                  setDate(e.target.value);
                  setChoice(A_DATE);
                }}
                aria-label="Exam date"
                className="h-9 w-auto"
              />
            </label>
          </div>
          <p
            className={cn(
              "mt-1 text-xs",
              picked === A_DATE && date && dateProblem
                ? "text-amber-800"
                : "text-stone-500",
            )}
          >
            {picked === A_DATE && (date || choices.length) && dateProblem
              ? dateProblem
              : choices.length
                ? "Your exams and quizzes from the planner. If one moves, the plan follows it the next time you regenerate."
                : "Tip: add the exam in the planner, and the plan follows it if its date moves."}
          </p>
        </fieldset>

        <WeekMinutesInput value={week} onChange={setDraft} />

        {replacing && (
          <p className="rounded-lg bg-stone-50 px-3 py-2 text-xs text-stone-600">
            This replaces your plan for the exam on{" "}
            {longDay(replacing.exam_date)}.
          </p>
        )}
        <ErrorNote error={create.error} />
        <div className="flex flex-wrap gap-2">
          <Button
            type="submit"
            disabled={
              create.isPending ||
              typeof minutes === "string" ||
              dateProblem !== null
            }
          >
            {create.isPending ? "Making your plan…" : "Make my plan"}
          </Button>
          {onCancel && (
            <Button type="button" variant="ghost" onClick={onCancel}>
              Cancel
            </Button>
          )}
        </div>
      </form>
    </Card>
  );
}
