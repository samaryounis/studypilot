"use client";

import Link from "next/link";
import { useState } from "react";
import type { StudySessionBrief, Topic } from "@/lib/api/types";
import { useMarkTopicDone, useRoadmap } from "@/hooks/useRoadmap";
import { useOpenSessions, useStartStudy } from "@/hooks/useStudy";
import { cn } from "@/lib/cn";
import { everythingKnown } from "@/lib/study";
import { Button, buttonStyles } from "@/components/ui/Button";
import { ErrorNote, Loading, Spinner } from "@/components/ui/Feedback";
import { RoadmapEditor } from "./RoadmapEditor";

const pct = (value: number) => `${Math.round(value * 100)}%`;

/**
 * The course split into topics, in the order to study them. Each topic shows
 * its slides, how much of it you were quizzed on, and how well you did.
 * "Start studying" opens a study session through the topics she doesn't know
 * yet; a topic's "Study" starts one there, and "Quiz" opens a quiz on it.
 */
export function RoadmapPanel({ courseId }: { courseId: string }) {
  const roadmap = useRoadmap(courseId);
  const [editing, setEditing] = useState(false);
  const openSessions = useOpenSessions();
  const start = useStartStudy();
  const open = openSessions.data?.find((s) => s.course_id === courseId);

  if (roadmap.isPending) return <Loading />;
  if (roadmap.isError) return <ErrorNote error={roadmap.error} />;
  // No course mastery here: the course card already shows it.
  const { topics, building, progress, can_edit } = roadmap.data;

  if (topics.length === 0) {
    return building ? (
      <p className="flex items-center gap-2 text-sm text-stone-500">
        <Spinner /> Organizing your slides into topics… This takes a few
        seconds.
      </p>
    ) : (
      <p className="text-sm text-stone-500">
        Upload a file in Materials first. Its topics show up here once it is
        “Ready”.
      </p>
    );
  }

  const names = new Map(topics.map((t) => [t.id, t.name]));
  const done = topics.filter((t) => t.my.done || t.my.progress >= 1).length;
  return (
    <div className="space-y-5">
      <header className="space-y-2">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-lg font-extrabold">Your roadmap</h2>
          <div className="flex items-center gap-3">
            <p className="text-sm text-stone-500">
              {done} of {topics.length} topics done
            </p>
            {can_edit && (
              <button
                type="button"
                onClick={() => setEditing(!editing)}
                className={cn(
                  "rounded-[12px] px-3 py-1.5 text-sm font-bold",
                  editing
                    ? "bg-ink text-white hover:bg-ink/85"
                    : "bg-white text-ink ring-1 ring-stone-200 hover:bg-stone-100",
                )}
              >
                {editing ? "Done editing" : "Edit roadmap"}
              </button>
            )}
          </div>
        </div>
        <Bar value={progress} label={`Course progress ${pct(progress)}`} />
        <p className="text-[13px] text-stone-500">
          Study the topics in order. Progress grows as quizzes cover a topic’s
          slides.
        </p>
        {building && (
          <p className="flex items-center gap-2 text-[13px] text-stone-500">
            <Spinner className="size-3" /> Writing topics with the AI… They
            update by themselves.
          </p>
        )}
        {!editing && (
          <StudyCard courseId={courseId} open={open} start={start} />
        )}
      </header>

      {editing ? (
        <RoadmapEditor
          courseId={courseId}
          topics={topics}
          building={building}
        />
      ) : (
        <ol className="space-y-3">
          {topics.map((topic) => (
            <TopicRow
              key={topic.id}
              courseId={courseId}
              topic={topic}
              start={start}
              hasOpenSession={Boolean(open)}
              prereqs={
                topic.prereqs
                  .map((id) => names.get(id))
                  .filter(Boolean) as string[]
              }
            />
          ))}
        </ol>
      )}
    </div>
  );
}

type Start = ReturnType<typeof useStartStudy>;

/** The way into Study Partner Mode: start a path, or go back to the open one. */
function StudyCard({
  courseId,
  open,
  start,
}: {
  courseId: string;
  open: StudySessionBrief | undefined;
  start: Start;
}) {
  // A topic's own "Study" shows its errors on its row.
  const mine = !start.variables?.topic_id;
  return (
    <div className="space-y-2 rounded-2xl bg-brand-50 px-4 py-3">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <div className="min-w-0 flex-1 basis-56">
          <p className="text-sm font-bold text-brand-900">
            {open ? "Your study session" : "Study with me"}
          </p>
          <p dir="auto" className="text-[13px] text-brand-800">
            {open
              ? `${open.current_title ?? "Next section"} · ${open.sections_done} of ${open.sections_total} sections done`
              : "A path through the topics you don’t know yet: a few slides at a time, with a short quiz after each part."}
          </p>
        </div>
        {open ? (
          <Link
            href={`/study/${open.id}`}
            className={buttonStyles({ size: "sm", className: "shrink-0" })}
          >
            Continue studying
          </Link>
        ) : (
          <Button
            size="sm"
            className="shrink-0"
            disabled={start.isPending}
            onClick={() =>
              start.mutate({ course_id: courseId, restudy: false })
            }
          >
            {start.isPending && mine ? "Planning your path…" : "Start studying"}
          </Button>
        )}
      </div>
      {mine && everythingKnown(start.error) ? (
        <div className="flex flex-wrap items-center gap-2 text-[13px] text-brand-900">
          <p>
            You already know every topic here well (80% or more). Pick one
            below, or
          </p>
          <button
            type="button"
            className="font-bold underline"
            disabled={start.isPending}
            onClick={() => start.mutate({ course_id: courseId, restudy: true })}
          >
            go over everything again
          </button>
        </div>
      ) : (
        mine && <ErrorNote error={start.error} />
      )}
    </div>
  );
}

function TopicRow({
  courseId,
  topic,
  prereqs,
  start,
  hasOpenSession,
}: {
  courseId: string;
  topic: Topic;
  prereqs: string[];
  start: Start;
  hasOpenSession: boolean;
}) {
  const mark = useMarkTopicDone(courseId);
  const { my } = topic;
  const complete = my.done || my.progress >= 1;
  const quiz = `/courses/${courseId}?tab=quiz&material=${topic.material_id}&from=${topic.page_from}&to=${topic.page_to}`;
  const starting = start.isPending && start.variables?.topic_id === topic.id;
  const startError =
    start.variables?.topic_id === topic.id ? start.error : null;

  function study() {
    const ask = `Start a study session from “${topic.name}”? Your open session in this course ends.`;
    if (hasOpenSession && !window.confirm(ask)) return;
    start.mutate({ course_id: courseId, topic_id: topic.id, restudy: false });
  }

  return (
    <li className="flex gap-3 rounded-2xl bg-stone-50 p-4">
      <span
        aria-hidden
        className={cn(
          "flex size-8 shrink-0 items-center justify-center rounded-full text-sm font-extrabold",
          complete
            ? "bg-emerald-500 text-white"
            : "bg-white text-ink ring-1 ring-stone-200",
        )}
      >
        {complete ? "✓" : topic.position}
      </span>

      <div className="min-w-0 flex-1 space-y-2">
        <div>
          <p dir="auto" className="font-bold">
            {topic.name}
          </p>
          {topic.summary && (
            <p
              dir="auto"
              className="text-[13px] leading-relaxed text-stone-600"
            >
              {topic.summary}
            </p>
          )}
          <p className="mt-1 text-xs text-stone-500">
            {topic.file_name} · {slides(topic)} · ~{topic.est_minutes} min
          </p>
          {prereqs.length > 0 && (
            <p dir="auto" className="text-xs text-stone-500">
              Builds on: {prereqs.join(", ")}
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <div className="w-40">
            <Bar
              value={my.progress}
              label={`${topic.name}: progress ${pct(my.progress)}`}
              small
            />
          </div>
          <span className="text-xs font-semibold text-stone-600">
            {my.done ? "Marked done" : `${pct(my.progress)} covered`}
          </span>
          <span className="text-xs text-stone-500">
            {my.mastery === null
              ? "Not quizzed yet"
              : `Mastery ${pct(my.mastery)}`}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-1">
          <button
            type="button"
            onClick={study}
            disabled={start.isPending}
            className="rounded-[12px] bg-brand-500 px-3.5 py-1.5 text-sm font-bold text-white hover:bg-brand-700 disabled:opacity-60"
          >
            {starting ? "Planning…" : "Study"}
          </button>
          <Link
            href={quiz}
            className="rounded-[12px] bg-white px-3.5 py-1.5 text-sm font-semibold text-ink ring-1 ring-stone-200 hover:bg-stone-100"
          >
            Quiz
          </Link>
          <Link
            href={`/materials/${topic.material_id}?page=${topic.page_from}&to=${topic.page_to}`}
            className="rounded-[12px] bg-white px-3.5 py-1.5 text-sm font-semibold text-ink ring-1 ring-stone-200 hover:bg-stone-100"
          >
            Slides
          </Link>
          <button
            type="button"
            disabled={mark.isPending}
            onClick={() =>
              mark.mutate({ topicId: topic.id, completed: !my.done })
            }
            className="ms-auto text-sm font-semibold text-brand-700 hover:text-brand-900 disabled:opacity-60"
          >
            {my.done ? "Undo done" : "Mark as done"}
          </button>
        </div>
        <ErrorNote error={mark.error ?? startError} />
      </div>
    </li>
  );
}

function Bar({
  value,
  label,
  small,
}: {
  value: number;
  label: string;
  small?: boolean;
}) {
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(value * 100)}
      className={cn(
        "overflow-hidden rounded-full bg-stone-200",
        small ? "h-1.5" : "h-2.5",
      )}
    >
      <div
        className="h-full rounded-full bg-brand-500 transition-[width]"
        style={{ width: pct(Math.min(1, value)) }}
      />
    </div>
  );
}

function slides(topic: Topic): string {
  return topic.page_from === topic.page_to
    ? `slide ${topic.page_from}`
    : `slides ${topic.page_from}–${topic.page_to}`;
}
