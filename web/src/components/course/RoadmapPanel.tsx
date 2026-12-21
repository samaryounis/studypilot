"use client";

import Link from "next/link";
import { useState } from "react";
import type { Citation, Topic } from "@/lib/api/types";
import { useMarkTopicDone, useRoadmap } from "@/hooks/useRoadmap";
import { cn } from "@/lib/cn";
import { ErrorNote, Loading, Spinner } from "@/components/ui/Feedback";
import { SlideDialog } from "@/components/viewer/SlideDialog";
import { RoadmapEditor } from "./RoadmapEditor";

const pct = (value: number) => `${Math.round(value * 100)}%`;

/**
 * The course split into topics, in the order to study them. Each topic shows
 * its slides, how much of it you were quizzed on, and how well you did;
 * "Study now" opens a quiz on its slides.
 */
export function RoadmapPanel({ courseId }: { courseId: string }) {
  const roadmap = useRoadmap(courseId);
  const [open, setOpen] = useState<Citation | null>(null);
  const [editing, setEditing] = useState(false);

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
              prereqs={
                topic.prereqs
                  .map((id) => names.get(id))
                  .filter(Boolean) as string[]
              }
              onSlides={() => setOpen(asCitation(topic))}
            />
          ))}
        </ol>
      )}
      {open && <SlideDialog citation={open} onClose={() => setOpen(null)} />}
    </div>
  );
}

function TopicRow({
  courseId,
  topic,
  prereqs,
  onSlides,
}: {
  courseId: string;
  topic: Topic;
  prereqs: string[];
  onSlides: () => void;
}) {
  const mark = useMarkTopicDone(courseId);
  const { my } = topic;
  const complete = my.done || my.progress >= 1;
  const study = `/courses/${courseId}?tab=quiz&material=${topic.material_id}&from=${topic.page_from}&to=${topic.page_to}`;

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
          <Link
            href={study}
            className="rounded-[12px] bg-brand-500 px-3.5 py-1.5 text-sm font-bold text-white hover:bg-brand-700"
          >
            Study now
          </Link>
          <button
            type="button"
            onClick={onSlides}
            className="rounded-[12px] bg-white px-3.5 py-1.5 text-sm font-semibold text-ink ring-1 ring-stone-200 hover:bg-stone-100"
          >
            Slides
          </button>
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
        <ErrorNote error={mark.error} />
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

function asCitation(topic: Topic): Citation {
  return {
    marker: "",
    material_id: topic.material_id,
    file_name: topic.file_name,
    page_start: topic.page_from,
    page_end: topic.page_to,
    snippet: "",
    viewer_url: `/materials/${topic.material_id}?page=${topic.page_from}`,
  };
}
