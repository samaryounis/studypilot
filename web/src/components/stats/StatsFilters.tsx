"use client";

import { CourseSelect } from "@/components/planner/CourseSelect";
import { cn } from "@/lib/cn";
import { RANGES, type RangeDays } from "@/lib/stats";

/** One row above the numbers it filters: the course, then the days. */
export function StatsFilters({
  courseId,
  onCourse,
  days,
  onDays,
}: {
  courseId: string;
  onCourse: (courseId: string) => void;
  days: RangeDays;
  onDays: (days: RangeDays) => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <label className="w-full sm:w-60">
        <span className="sr-only">Course</span>
        <CourseSelect
          value={courseId}
          onChange={onCourse}
          none="All courses"
          id="stats-course"
        />
      </label>
      <div
        className="inline-flex rounded-xl bg-stone-100 p-1"
        role="group"
        aria-label="Days"
      >
        {RANGES.map((n) => (
          <button
            key={n}
            type="button"
            aria-pressed={days === n}
            onClick={() => onDays(n)}
            className={cn(
              "rounded-[10px] px-3.5 py-1.5 text-sm font-semibold",
              days === n
                ? "bg-white text-ink shadow-sm"
                : "text-stone-600 hover:text-ink",
            )}
          >
            Last {n} days
          </button>
        ))}
      </div>
    </div>
  );
}
