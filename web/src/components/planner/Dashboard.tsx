"use client";

import { CourseList } from "@/components/course/CourseList";
import { TodayPlanPanel } from "@/components/plan/TodayPlanPanel";
import { TodoPanel, UpcomingPanel } from "./DashboardPanels";

/** The home page: today's study, what's coming up and what's left to do,
 * beside the courses. */
export function Dashboard() {
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_380px] lg:items-start">
      <div className="space-y-6 lg:order-last lg:sticky lg:top-4">
        <TodayPlanPanel />
        <UpcomingPanel />
        <TodoPanel />
      </div>
      <CourseList />
    </div>
  );
}
