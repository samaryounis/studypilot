"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCourses } from "@/hooks/useCourses";
import { courseTone, shortName } from "@/lib/courseTone";

/** The courses as coloured pills in the header; the open one is dark. */
export function CourseNav() {
  const courses = useCourses();
  const { courseId } = useParams<{ courseId?: string }>();
  if (!courses.data?.length) return null;
  return (
    <nav
      aria-label="Courses"
      className="-mx-1 flex min-w-0 gap-2 overflow-x-auto px-1 py-1 [scrollbar-width:none]"
    >
      {courses.data.map((course, i) => {
        const tone = courseTone(i);
        const current = course.id === courseId;
        return (
          <Link
            key={course.id}
            href={`/courses/${course.id}`}
            aria-current={current ? "page" : undefined}
            title={course.name}
            style={current ? undefined : { background: tone.bg, color: tone.fg }}
            className={
              current
                ? "shrink-0 whitespace-nowrap rounded-full bg-ink px-3.5 py-2 text-[13px] font-bold text-white"
                : "shrink-0 whitespace-nowrap rounded-full px-3.5 py-2 text-[13px] font-semibold transition-[filter] hover:brightness-95"
            }
          >
            {shortName(course.name)}
          </Link>
        );
      })}
    </nav>
  );
}
