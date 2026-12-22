"use client";

import Link from "next/link";
import { useCallback, useRef, useState } from "react";
import type { Course } from "@/lib/api/types";
import {
  useCourses,
  useDeleteCourse,
  useRenameCourse,
} from "@/hooks/useCourses";
import { useCourseProgress } from "@/hooks/useProgress";
import { useDismiss } from "@/hooks/useDismiss";
import { courseTone } from "@/lib/courseTone";
import { MasteryRing, weekLine } from "@/components/progress/MasteryRing";
import { Button } from "@/components/ui/Button";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { Input } from "@/components/ui/Field";
import { CreateCourseForm } from "./CreateCourseForm";

export function CourseList() {
  const courses = useCourses();

  if (courses.isPending) return <Loading />;
  if (courses.isError) return <ErrorNote error={courses.error} />;

  return (
    <div className="space-y-10">
      <CreateCourseForm first={courses.data.length === 0} />

      {courses.data.length > 0 && (
        <section>
          <h2 className="text-[24px] font-extrabold tracking-[-0.02em]">
            Your courses
          </h2>
          <ul className="mt-4 grid gap-4 sm:grid-cols-2">
            {courses.data.map((course, i) => (
              <li key={course.id}>
                <CourseTile course={course} index={i} />
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

/** A course on the home page: its colour, name and mastery, and a ⋯ menu. */
function CourseTile({ course, index }: { course: Course; index: number }) {
  const progress = useCourseProgress(course.id);
  const [renaming, setRenaming] = useState(false);
  const tone = courseTone(index);
  const label = [course.code, course.term].filter(Boolean).join(" · ");
  const data = progress.data;
  const isAdmin = course.role === "admin";

  if (renaming)
    return <RenameTile course={course} onDone={() => setRenaming(false)} />;

  return (
    // The link covers the whole tile (its ::after); the menu sits above it.
    <div className="relative flex h-full items-center gap-4 rounded-card bg-white p-5 transition-shadow hover:shadow-[0_8px_30px_rgb(20_33_61/0.08)]">
      <span
        aria-hidden="true"
        className="grid size-11 shrink-0 place-items-center self-start rounded-[14px] text-lg font-extrabold"
        style={{ background: tone.bg, color: tone.fg }}
      >
        {course.name.trim()[0]?.toUpperCase()}
      </span>
      <div className="min-w-0 flex-1">
        {label && (
          <p className="truncate text-xs font-bold text-stone-500">{label}</p>
        )}
        <Link
          href={`/courses/${course.id}`}
          dir="auto"
          className="block text-[17px] font-extrabold leading-snug tracking-[-0.01em] after:absolute after:inset-0 after:rounded-card"
        >
          {course.name}
        </Link>
        <p className="mt-1 text-[13px] text-stone-500">
          {data ? weekLine(data.week_change, data.answered) : " "}
        </p>
      </div>
      <MasteryRing
        value={data?.mastery ?? null}
        size={64}
        track="#EEF0F6"
        text="#14213D"
      />
      {isAdmin && (
        <CourseMenu course={course} onRename={() => setRenaming(true)} />
      )}
    </div>
  );
}

function CourseMenu({
  course,
  onRename,
}: {
  course: Course;
  onRename: () => void;
}) {
  const remove = useDeleteCourse(course.id);
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useDismiss(
    box,
    open,
    useCallback(() => setOpen(false), []),
  );

  function onDelete() {
    setOpen(false);
    const sure = window.confirm(
      `Delete "${course.name}"? Its slides, chats and quiz results will be gone.`,
    );
    if (sure)
      remove.mutate(undefined, { onError: (e) => window.alert(e.message) });
  }

  const item =
    "block w-full rounded-xl px-3 py-2 text-start text-sm font-semibold hover:bg-stone-50";
  return (
    <div ref={box} className="relative z-10 -me-2 self-start">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-label={`Options for ${course.name}`}
        disabled={remove.isPending}
        className="grid size-8 place-items-center rounded-full text-stone-500 hover:bg-stone-100 hover:text-ink"
      >
        <svg
          viewBox="0 0 20 20"
          className="size-5"
          fill="currentColor"
          aria-hidden="true"
        >
          <circle cx="4" cy="10" r="1.7" />
          <circle cx="10" cy="10" r="1.7" />
          <circle cx="16" cy="10" r="1.7" />
        </svg>
      </button>
      {open && (
        <div className="absolute end-0 top-full z-30 mt-1 w-40 rounded-[18px] bg-white p-2 shadow-[0_12px_40px_rgb(20_33_61/0.16)] ring-1 ring-stone-200">
          <button
            type="button"
            className={item}
            onClick={() => {
              setOpen(false);
              onRename();
            }}
          >
            Rename
          </button>
          <button
            type="button"
            className={`${item} text-brand-800`}
            onClick={onDelete}
          >
            Delete
          </button>
        </div>
      )}
    </div>
  );
}

function RenameTile({
  course,
  onDone,
}: {
  course: Course;
  onDone: () => void;
}) {
  const rename = useRenameCourse(course.id);
  const [name, setName] = useState(course.name);
  const unchanged = name.trim() === course.name;

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (unchanged) return onDone();
    rename.mutate(name.trim(), { onSuccess: onDone });
  }

  return (
    <form
      onSubmit={onSubmit}
      onKeyDown={(e) => e.key === "Escape" && onDone()}
      className="flex h-full flex-col justify-center gap-3 rounded-card bg-white p-5 ring-2 ring-brand-500"
    >
      <Input
        aria-label="Course name"
        dir="auto"
        value={name}
        onChange={(e) => setName(e.target.value)}
        maxLength={120}
        autoFocus
        required
      />
      <ErrorNote error={rename.error} />
      <div className="flex gap-2">
        <Button
          type="submit"
          size="sm"
          disabled={!name.trim() || rename.isPending}
        >
          {rename.isPending ? "Saving…" : "Save"}
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={onDone}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
