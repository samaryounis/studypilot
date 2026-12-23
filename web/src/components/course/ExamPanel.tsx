"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { left, useUsage } from "@/hooks/useAccess";
import { useCreateExam, useExams } from "@/hooks/useExam";
import { useMaterials } from "@/hooks/useMaterials";
import { useRoadmap } from "@/hooks/useRoadmap";
import type { ExamHistoryItem } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import {
  EXAM_MAX_MINUTES,
  EXAM_MAX_QUESTIONS,
  EXAM_MIN_MINUTES,
  EXAM_MIN_QUESTIONS,
  examParts,
  examScope,
  suggestedMinutes,
  type ExamPart,
} from "@/lib/exam";
import { dateTime, percent } from "@/lib/format";
import { Badge } from "@/components/ui/Badge";
import { Button, buttonStyles } from "@/components/ui/Button";
import { Card, CardTitle } from "@/components/ui/Card";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { Input, Label } from "@/components/ui/Field";
import { scoreTone } from "@/components/study/ScoreRing";
import { PastPapers } from "./PastPapers";
import { QuestionTypes, total, type TypeCounts } from "./QuestionTypes";

const SUGGESTED_MINUTES = [15, 20, 30, 45, 60, 90, 120, 180];

/** The Exam tab: a running exam to continue, or a new one to set up; exams
 * like an old one of the doctor's; then the past exams with their scores. */
export function ExamPanel({ courseId }: { courseId: string }) {
  const exams = useExams(courseId);
  const materials = useMaterials(courseId);

  if (exams.isPending || materials.isPending) return <Loading />;
  if (exams.isError) return <ErrorNote error={exams.error} />;
  const ready = materials.data?.filter((m) => m.status === "ready") ?? [];
  const running = exams.data.find((e) => e.status === "in_progress");

  return (
    <div className="max-w-2xl space-y-8">
      {running ? (
        <RunningExam exam={running} />
      ) : ready.length === 0 ? (
        <p className="text-sm text-stone-500">
          Upload a file in Materials first. You can take an exam once it shows
          “Ready”.
        </p>
      ) : (
        <ExamSetup courseId={courseId} files={ready} />
      )}
      {ready.length > 0 && (
        <PastPapers courseId={courseId} examRunning={running !== undefined} />
      )}
      {exams.data.some((e) => e.status === "graded") && (
        <PastExams exams={exams.data.filter((e) => e.status === "graded")} />
      )}
    </div>
  );
}

function RunningExam({ exam }: { exam: ExamHistoryItem }) {
  return (
    <Card className="border-2 border-brand-200 bg-brand-50/40 shadow-none">
      <CardTitle>You have an exam running</CardTitle>
      <p className="mt-1 text-sm text-stone-600">
        {exam.question_count} questions · {exam.answered} answered · ends at{" "}
        {new Date(exam.ends_at).toLocaleTimeString("en-US", {
          hour: "numeric",
          minute: "2-digit",
        })}
        . The clock keeps running while the page is closed.
      </p>
      <Link
        href={`/exams/${exam.id}`}
        className={buttonStyles({ className: "mt-4" })}
      >
        Continue exam
      </Link>
    </Card>
  );
}

function ExamSetup({
  courseId,
  files,
}: {
  courseId: string;
  files: { id: string; file_name: string; page_count?: number | null }[];
}) {
  const router = useRouter();
  const roadmap = useRoadmap(courseId);
  const create = useCreateExam();
  const usage = useUsage();
  const examsLeft = usage.data
    ? left(usage.data.quizzes_used, usage.data.quizzes_limit)
    : null;
  const [counts, setCounts] = useState<TypeCounts>({
    mcq: 14,
    true_false: 3,
    multi: 3,
  });
  const [minutes, setMinutes] = useState<string | null>(null); // null: follow the count
  const [unticked, setUnticked] = useState<Set<string>>(new Set()); // all ticked at first

  if (roadmap.isPending) return <Loading />;
  const parts = examParts(roadmap.data?.topics ?? [], files);
  const ticked = new Set(
    parts.map((p) => p.id).filter((id) => !unticked.has(id)),
  );
  const count = total(counts);
  const time = minutes ?? String(suggestedMinutes(count));
  const duration = Number(time);
  const badCount = count < EXAM_MIN_QUESTIONS || count > EXAM_MAX_QUESTIONS;
  const badTime =
    !Number.isInteger(duration) ||
    duration < EXAM_MIN_MINUTES ||
    duration > EXAM_MAX_MINUTES;

  const toggle = (ids: string[], on: boolean) =>
    setUnticked((old) => {
      const next = new Set(old);
      for (const id of ids) {
        if (on) next.delete(id);
        else next.add(id);
      }
      return next;
    });

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    create.mutate(
      {
        course_id: courseId,
        duration_minutes: duration,
        counts,
        ...examScope(parts, ticked),
      },
      { onSuccess: (exam) => router.push(`/exams/${exam.id}`) },
    );
  }

  return (
    <Card className="p-0 shadow-none">
      <CardTitle>New mock exam</CardTitle>
      <p className="mt-1 text-sm text-stone-500">
        A timed exam on the topics you pick, shared out by how many slides each
        has. Answers stay hidden until you submit; then you get your score per
        topic.
      </p>
      <form onSubmit={onSubmit} className="mt-4 space-y-5">
        <PartPicker
          parts={parts}
          ticked={ticked}
          onToggle={toggle}
          building={roadmap.data?.building}
        />

        <QuestionTypes
          counts={counts}
          max={EXAM_MAX_QUESTIONS}
          onChange={setCounts}
        />
        {count > 0 && count < EXAM_MIN_QUESTIONS && (
          <p className="-mt-3 text-sm text-amber-800">
            An exam has at least {EXAM_MIN_QUESTIONS} questions.
          </p>
        )}

        <label className="block">
          <Label>Time in minutes</Label>
          <Input
            type="number"
            min={EXAM_MIN_MINUTES}
            max={EXAM_MAX_MINUTES}
            step={1}
            list="exam-minutes"
            value={time}
            onChange={(e) => setMinutes(e.target.value)}
            className="max-w-48"
          />
          <datalist id="exam-minutes">
            {SUGGESTED_MINUTES.map((m) => (
              <option key={m} value={m} />
            ))}
          </datalist>
          <span className="mt-1 block text-xs text-stone-500">
            {badTime
              ? `Choose ${EXAM_MIN_MINUTES} to ${EXAM_MAX_MINUTES} minutes.`
              : "No pausing: the clock keeps running if you close the page, and the exam is handed in by itself when time is up."}
          </span>
        </label>

        <p className="rounded-lg bg-stone-50 px-3 py-2 text-xs text-stone-600">
          While the exam runs, this course’s tutor and quizzes wait until you
          submit. It’s a study tool, not an exam proctor.
        </p>
        <ErrorNote error={create.error} />
        {examsLeft === 0 && (
          <p className="text-sm text-amber-800">
            You’ve started today’s quizzes and exams. You can start more after
            midnight.
          </p>
        )}
        <Button
          type="submit"
          disabled={
            create.isPending ||
            badCount ||
            badTime ||
            ticked.size === 0 ||
            examsLeft === 0
          }
        >
          {create.isPending
            ? "Writing your exam… (this can take a minute)"
            : "Start exam"}
        </Button>
      </form>
    </Card>
  );
}

/** Topics grouped by file, all ticked at first. A file without topics yet
 * is one line of its own. */
function PartPicker({
  parts,
  ticked,
  onToggle,
  building,
}: {
  parts: ExamPart[];
  ticked: Set<string>;
  onToggle: (ids: string[], on: boolean) => void;
  building?: boolean;
}) {
  const files = [...new Set(parts.map((p) => p.fileName))];
  const all = parts.map((p) => p.id);
  const allOn = ticked.size === parts.length;
  return (
    <fieldset>
      <div className="mb-1 flex items-center justify-between">
        <legend className="text-xs font-medium text-stone-600">Topics</legend>
        <button
          type="button"
          className="text-xs font-medium text-brand-700 hover:text-brand-900"
          onClick={() => onToggle(all, !allOn)}
        >
          {allOn ? "Clear" : "Select all"}
        </button>
      </div>
      <div className="max-h-80 divide-y divide-stone-100 overflow-y-auto rounded-lg border border-stone-200">
        {files.map((file) => {
          const inFile = parts.filter((p) => p.fileName === file);
          const whole = inFile.length === 1 && inFile[0].kind === "file";
          const ids = inFile.map((p) => p.id);
          const on = ids.filter((id) => ticked.has(id)).length;
          return (
            <div key={file} className="py-1">
              <label className="flex cursor-pointer items-center gap-3 px-3 py-1.5 text-sm font-semibold hover:bg-stone-50">
                <input
                  type="checkbox"
                  checked={on === ids.length}
                  ref={(el) => {
                    if (el) el.indeterminate = on > 0 && on < ids.length;
                  }}
                  onChange={() => onToggle(ids, on < ids.length)}
                  className="size-4 accent-brand-600"
                />
                <span className="flex-1 truncate">{file}</span>
                {whole && (
                  <span className="text-xs font-normal text-stone-400">
                    {inFile[0].slides ? `${inFile[0].slides} slides · ` : ""}no
                    topics yet
                  </span>
                )}
              </label>
              {!whole &&
                inFile.map((p) => (
                  <label
                    key={p.id}
                    className="flex cursor-pointer items-center gap-3 py-1 pl-10 pr-3 text-sm hover:bg-stone-50"
                  >
                    <input
                      type="checkbox"
                      checked={ticked.has(p.id)}
                      onChange={() => onToggle([p.id], !ticked.has(p.id))}
                      className="size-4 accent-brand-600"
                    />
                    <span dir="auto" className="flex-1 truncate">
                      {p.name}
                    </span>
                    <span className="text-xs text-stone-400">
                      {p.slides} slides
                    </span>
                  </label>
                ))}
            </div>
          );
        })}
      </div>
      <p
        className={cn(
          "mt-1 text-xs",
          ticked.size ? "text-stone-500" : "text-amber-800",
        )}
      >
        {ticked.size === 0
          ? "Pick at least one topic."
          : allOn
            ? "The whole course."
            : `${ticked.size} of ${parts.length} picked.`}
        {building && " Some files are still being organized into topics."}
      </p>
    </fieldset>
  );
}

function PastExams({ exams }: { exams: ExamHistoryItem[] }) {
  return (
    <section>
      <h2 className="mb-2 text-sm font-semibold text-stone-700">Past exams</h2>
      <ul className="divide-y divide-stone-100 rounded-lg border border-stone-200">
        {exams.map((e) => (
          <li key={e.id}>
            <Link
              href={`/exams/${e.id}`}
              className="flex items-center gap-3 px-3 py-2.5 text-sm hover:bg-stone-50"
            >
              <span className="min-w-0 flex-1">
                <span className="font-medium">{dateTime(e.started_at)}</span>
                <span className="text-stone-500">
                  {" "}
                  · {e.question_count} questions · {e.duration_minutes} min
                </span>
                {e.ended_by === "time" && (
                  <span className="text-stone-400"> · time ran out</span>
                )}
                {e.paper_title && (
                  <span
                    dir="auto"
                    className="block truncate text-xs text-stone-500"
                  >
                    Like {e.paper_title}
                  </span>
                )}
              </span>
              <span
                className="font-bold tabular-nums"
                style={{ color: scoreTone(e.pct ?? 0).color }}
              >
                {percent(e.pct)}
              </span>
              <Badge>Results →</Badge>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
