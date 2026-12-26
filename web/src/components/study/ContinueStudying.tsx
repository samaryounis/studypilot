"use client";

import Link from "next/link";
import { CourseChip } from "@/components/planner/Rows";
import { buttonStyles } from "@/components/ui/Button";
import { useOpenSessions } from "@/hooks/useStudy";

/** The home page's way back into a study session left halfway. Hidden when
 * there is none; a course's Roadmap tab starts one. */
export function ContinueStudying() {
  const open = useOpenSessions();
  if (!open.data?.length) return null;
  return (
    <section className="rounded-card bg-white p-5">
      <h2 className="text-lg font-extrabold tracking-[-0.01em] text-ink">
        Continue studying
      </h2>
      <ul className="mt-2 divide-y divide-stone-100">
        {open.data.map((session) => (
          <li
            key={session.id}
            className="flex items-center gap-3 py-3 first:pt-1 last:pb-0"
          >
            <div className="min-w-0 flex-1">
              <CourseChip id={session.course_id} name={session.course_name} />
              {session.current_title && (
                <p dir="auto" className="mt-1 truncate text-sm font-semibold">
                  {session.current_title}
                </p>
              )}
              <p className="text-xs text-stone-500">
                {session.sections_done} of {session.sections_total} sections
                done
              </p>
            </div>
            <Link
              href={`/study/${session.id}`}
              className={buttonStyles({ size: "sm", className: "shrink-0" })}
            >
              Continue
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
