"use client";

import { useState } from "react";
import { usePlan } from "@/hooks/usePlan";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { PlanCalendar } from "@/components/plan/PlanCalendar";
import { PlanForm } from "@/components/plan/PlanForm";

/** The Plan tab: the course's study plan day by day, or the form to make
 * one (also over a plan, to plan for another exam). */
export function PlanPanel({ courseId }: { courseId: string }) {
  const plan = usePlan(courseId);
  const [planning, setPlanning] = useState(false);

  if (plan.isPending) return <Loading />;
  if (plan.isError) return <ErrorNote error={plan.error} />;
  if (!plan.data || planning)
    return (
      <PlanForm
        courseId={courseId}
        replacing={plan.data ?? undefined}
        onCancel={plan.data ? () => setPlanning(false) : undefined}
        onDone={() => setPlanning(false)}
      />
    );
  return (
    <PlanCalendar
      courseId={courseId}
      plan={plan.data}
      onNewPlan={() => setPlanning(true)}
    />
  );
}
