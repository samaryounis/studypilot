"use client";

import { CourseList } from "@/components/course/CourseList";
import { TodayPlanPanel } from "@/components/plan/TodayPlanPanel";
import { ContinueStudying } from "@/components/study/ContinueStudying";
import { TodoPanel, UpcomingPanel } from "./DashboardPanels";

/** The home page: a study session to go back to, today's study, what's
 * coming up and what's left to do, beside the courses. */
export function Dashboard() {
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_380px] lg:items-start">
      <div className="space-y-6 lg:order-last lg:sticky lg:top-4">
        <ContinueStudying />
        <TodayPlanPanel />
        <UpcomingPanel />
        <TodoPanel />
      </div>
      <CourseList />
    </div>
  );
}
