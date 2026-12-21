"use client";

import Link from "next/link";
import type { Course } from "@/lib/api/types";
import { useCourses } from "@/hooks/useCourses";
import { useCourseProgress } from "@/hooks/useProgress";
import { courseTone } from "@/lib/courseTone";
import { MasteryRing, weekLine } from "@/components/progress/MasteryRing";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { CreateCourseForm } from "./CreateCourseForm";

export function CourseList() {
  const courses = useCourses();

  if (courses.isPending) return <Loading />;
  if (courses.isError) return <ErrorNote error={courses.error} />;

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-[28px] font-extrabold tracking-[-0.02em]">Your courses</h1>
        <p className="mt-1 text-sm text-stone-500">
          Upload your slides, ask questions about them, and quiz yourself.
        </p>
      </div>

      {courses.data.length > 0 && (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {courses.data.map((course, i) => (
            <li key={course.id}>
              <CourseTile course={course} index={i} />
            </li>
          ))}
        </ul>
      )}

      <CreateCourseForm first={courses.data.length === 0} />
    </div>
  );
}

/** A course on the home page: its colour, name and mastery. */
function CourseTile({ course, index }: { course: Course; index: number }) {
  const progress = useCourseProgress(course.id);
  const tone = courseTone(index);
  const label = [course.code, course.term].filter(Boolean).join(" · ");
  const data = progress.data;
  return (
    <Link
      href={`/courses/${course.id}`}
      className="group flex h-full items-center gap-4 rounded-card bg-white p-5 transition-shadow hover:shadow-[0_8px_30px_rgb(20_33_61/0.08)]"
    >
      <span
        aria-hidden="true"
        className="grid size-11 shrink-0 place-items-center self-start rounded-[14px] text-lg font-extrabold"
        style={{ background: tone.bg, color: tone.fg }}
      >
        {course.name.trim()[0]?.toUpperCase()}
      </span>
      <div className="min-w-0 flex-1">
        {label && <p className="truncate text-xs font-bold text-stone-500">{label}</p>}
        <p dir="auto" className="text-[17px] font-extrabold leading-snug tracking-[-0.01em]">
          {course.name}
        </p>
        <p className="mt-1 text-[13px] text-stone-500">
          {data ? weekLine(data.week_change, data.answered) : " "}
        </p>
      </div>
      <MasteryRing value={data?.mastery ?? null} size={64} track="#EEF0F6" text="#14213D" />
    </Link>
  );
}
