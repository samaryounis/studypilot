"use client";

import Link from "next/link";
import { useTodayPlans } from "@/hooks/usePlan";
import type { TodayPlan } from "@/lib/api/types";
import { addDays, daysLeftLabel, duration } from "@/lib/plans";
import { CourseChip } from "@/components/planner/Rows";
import { PlanItemRow } from "./PlanItemRow";

/** The home page's "Today's study": today's items from each course's plan,
 * to tick right here. Hidden until she has a plan; each course's Plan tab
 * offers one. */
export function TodayPlanPanel() {
  const plans = useTodayPlans();
  if (!plans.data?.length) return null;
  return (
    <section className="rounded-card bg-white p-5">
      <h2 className="text-lg font-extrabold tracking-[-0.01em] text-ink">
        Today&apos;s study
      </h2>
      <div className="mt-2 divide-y divide-stone-100">
        {plans.data.map((plan) => (
          <CoursePlan key={plan.plan_id} plan={plan} />
        ))}
      </div>
    </section>
  );
}

function CoursePlan({ plan }: { plan: TodayPlan }) {
  const href = `/courses/${plan.course_id}?tab=plan`;
  const today = addDays(plan.exam_date, -plan.days_left);
  const left = plan.items
    .filter((i) => !i.done)
    .reduce((sum, i) => sum + i.minutes, 0);
  return (
    <div className="py-3 first:pt-1 last:pb-0">
      <div className="flex items-center justify-between gap-2">
        <CourseChip id={plan.course_id} name={plan.course_name} />
        <span className="shrink-0 text-xs font-bold text-stone-500">
          {daysLeftLabel(plan.days_left)}
          {left > 0 && ` · ${duration(left)} today`}
        </span>
      </div>
      {plan.items.length === 0 ? (
        <p className="mt-2 text-sm text-stone-600">
          {plan.days_left === 0
            ? "Your exam is today. Good luck!"
            : "Nothing planned today."}
        </p>
      ) : (
        <ul className="mt-1 divide-y divide-stone-100">
          {plan.items.map((item) => (
            <PlanItemRow
              key={item.id}
              courseId={plan.course_id}
              item={item}
              today={today}
              lastDay={addDays(plan.exam_date, -1)}
              canMove={false}
            />
          ))}
        </ul>
      )}
      <Link
        href={href}
        className={
          plan.behind_items > 0
            ? "mt-1 inline-block text-sm font-bold text-amber-800 hover:underline"
            : "mt-1 inline-block text-sm font-bold text-brand-700 hover:underline"
        }
      >
        {plan.behind_items > 0
          ? `${plan.behind_items} missed on earlier days: catch up →`
          : "Open plan →"}
      </Link>
    </div>
  );
}
