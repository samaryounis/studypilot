"use client";

import type { CourseDetail } from "@/lib/api/types";
import { useCourseProgress } from "@/hooks/useProgress";
import { cn } from "@/lib/cn";
import { MasteryRing, weekLine } from "./MasteryRing";

/** The dark card: course name and the mastery ring. */
export function CourseCard({ course, compact }: { course: CourseDetail; compact?: boolean }) {
  const progress = useCourseProgress(course.id);
  const data = progress.data;
  const label = course.code || course.term;
  return (
    <div
      className={cn(
        "rounded-card bg-ink text-white",
        compact ? "flex items-center gap-4 p-4" : "p-[22px]",
      )}
    >
      <div className={cn(compact && "min-w-0 flex-1")}>
        {label && <p className="text-[13px] text-ink-muted">{label}</p>}
        <h1
          dir="auto"
          className={cn(
            "font-extrabold leading-tight tracking-[-0.02em]",
            compact ? "truncate text-lg" : "mb-[18px] mt-1 text-[21px]",
          )}
        >
          {course.name}
        </h1>
        {compact && data && (
          <p className="text-[13px] text-ink-muted">{weekLine(data.week_change, data.answered)}</p>
        )}
      </div>
      {compact ? (
        <MasteryRing value={data?.mastery ?? null} size={56} />
      ) : (
        <div className="flex items-center gap-4">
          <MasteryRing value={data?.mastery ?? null} />
          <div>
            <p className="text-[15px] font-bold">Mastery</p>
            <p className="mt-0.5 text-[13px] leading-[1.4] text-ink-muted">
              From your quiz answers.
              <br />
              {data ? weekLine(data.week_change, data.answered) : " "}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
