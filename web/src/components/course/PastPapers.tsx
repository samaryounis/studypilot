"use client";

import { useRouter } from "next/navigation";
import { useId, useRef, useState } from "react";
import { left, useUsage } from "@/hooks/useAccess";
import {
  useDeletePastPaper,
  usePastPapers,
  useRetryPastPaper,
  useStartPaperExam,
  useUploadPastPaper,
} from "@/hooks/usePastPapers";
import type { PaperSlot, PastPaper } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { EXAM_MAX_MINUTES, EXAM_MIN_MINUTES } from "@/lib/exam";
import { fileSize, shortDate } from "@/lib/format";
import {
  isPaperBusy,
  paperGaps,
  slotState,
  type SlotState,
} from "@/lib/pastPapers";
import { Badge, type Tone } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorNote, Loading, Spinner } from "@/components/ui/Feedback";
import { Input, Label } from "@/components/ui/Field";

// What the server reads: a PDF, or photos of the pages (iPhone ones too).
const ACCEPT =
  "application/pdf,image/jpeg,image/png,image/webp,image/heic,image/heif,.heic,.heif";
const MAX_FILES = 20;

const SLOT_BADGE: Record<SlotState, { tone: Tone; label: string }> = {
  ready: { tone: "good", label: "Ready" },
  missing: { tone: "partial", label: "Not in your files" },
  unwritten: { tone: "neutral", label: "Not written yet" },
};

const KIND: Record<PaperSlot["type"], string> = {
  mcq: "Choice",
  true_false: "True/False",
  multi: "Choose all",
};

/** The Exam tab's old exams: upload one, follow the AI reading it and
 * writing questions like its own, then take exams like it. */
export function PastPapers({
  courseId,
  examRunning,
}: {
  courseId: string;
  examRunning: boolean;
}) {
  const papers = usePastPapers(courseId);
  const titleId = useId();
  return (
    <section aria-labelledby={titleId} className="space-y-3">
      <div>
        <h2 id={titleId} className="text-sm font-semibold text-stone-700">
          Like your doctor’s exam
        </h2>
        <p className="mt-1 text-sm text-stone-500">
          Upload an old exam of this course, as a PDF or photos of its pages.
          StudyPilot reads its choice questions and writes new ones like them
          from your slides: the same kinds of questions on the same ideas, in
          its order, and new ones every time you take it.
        </p>
      </div>
      <PaperUpload courseId={courseId} />
      {papers.isPending && <Loading />}
      <ErrorNote error={papers.error} />
      {papers.data?.map((paper) => (
        <PaperCard
          key={paper.id}
          paper={paper}
          courseId={courseId}
          examRunning={examRunning}
        />
      ))}
    </section>
  );
}

/** Pick the pages (one PDF, or a photo per page), check them, then send. */
function PaperUpload({ courseId }: { courseId: string }) {
  const upload = useUploadPastPaper(courseId);
  const input = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [dragging, setDragging] = useState(false);

  function add(list: FileList | null) {
    if (!list?.length) return;
    upload.reset();
    setFiles((old) => [...old, ...Array.from(list)].slice(0, MAX_FILES));
  }

  return (
    <div className="space-y-2">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          add(e.dataTransfer.files);
        }}
        className={cn(
          "flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed px-6 py-6 text-center",
          dragging
            ? "border-brand-500 bg-brand-50"
            : "border-stone-300 bg-white",
        )}
      >
        <p className="text-sm text-stone-600">
          Drop an old exam here: a <strong>PDF</strong> or{" "}
          <strong>photos</strong> of its pages. Or
        </p>
        <Button
          type="button"
          variant="secondary"
          onClick={() => input.current?.click()}
          disabled={upload.isPending || files.length >= MAX_FILES}
        >
          {files.length ? "Add more pages" : "Choose files"}
        </Button>
        <input
          ref={input}
          type="file"
          multiple
          accept={ACCEPT}
          className="sr-only"
          aria-label="Upload an old exam: a PDF or photos of its pages"
          onChange={(e) => {
            add(e.target.files);
            e.target.value = ""; // allow picking the same file again
          }}
        />
        <p className="text-xs text-stone-400">
          All the pages of one exam, up to {MAX_FILES} files. Only its choice
          questions are used.
        </p>
      </div>

      {files.length > 0 && (
        <Card className="space-y-3 rounded-2xl bg-stone-50 p-4 shadow-none">
          <p className="text-sm font-medium">
            One exam, in {files.length} {files.length === 1 ? "file" : "files"}:
          </p>
          <ol className="space-y-1 text-sm">
            {files.map((file, i) => (
              <li
                key={`${file.name}-${file.size}-${i}`}
                className="flex items-center gap-2"
              >
                <span className="w-5 text-right text-xs text-stone-400">
                  {i + 1}.
                </span>
                <span className="min-w-0 flex-1 truncate">{file.name}</span>
                <span className="text-xs text-stone-400">
                  {fileSize(file.size)}
                </span>
                <button
                  type="button"
                  onClick={() => setFiles(files.filter((_, j) => j !== i))}
                  disabled={upload.isPending}
                  className="rounded px-1 text-xs text-stone-500 hover:text-rose-700"
                  aria-label={`Remove ${file.name}`}
                >
                  ✕
                </button>
              </li>
            ))}
          </ol>
          <div className="flex flex-wrap gap-2">
            <Button
              onClick={() =>
                upload.mutate(files, { onSuccess: () => setFiles([]) })
              }
              disabled={upload.isPending}
            >
              {upload.isPending ? "Uploading…" : "Read this exam"}
            </Button>
            <Button
              variant="ghost"
              onClick={() => setFiles([])}
              disabled={upload.isPending}
            >
              Clear
            </Button>
          </div>
        </Card>
      )}
      <ErrorNote error={upload.error} />
    </div>
  );
}

function statusBadge(paper: PastPaper): { tone: Tone; label: string } {
  if (paper.status === "reading") return { tone: "busy", label: "Reading" };
  if (paper.status === "writing")
    return { tone: "busy", label: "Writing questions" };
  if (paper.status === "failed") return { tone: "bad", label: "Failed" };
  return { tone: "good", label: "Ready" };
}

function PaperCard({
  paper,
  courseId,
  examRunning,
}: {
  paper: PastPaper;
  courseId: string;
  examRunning: boolean;
}) {
  const router = useRouter();
  const start = useStartPaperExam(courseId);
  const retry = useRetryPastPaper(courseId);
  const remove = useDeletePastPaper(courseId);
  const usage = useUsage();
  const examsLeft = usage.data
    ? left(usage.data.quizzes_used, usage.data.quizzes_limit)
    : null;
  const [minutes, setMinutes] = useState<string | null>(null); // null: suggested

  const busy = isPaperBusy(paper);
  const badge = statusBadge(paper);
  const { missing, unwritten } = paperGaps(paper);
  const time = minutes ?? String(paper.suggested_minutes);
  const duration = Number(time);
  const badTime =
    !Number.isInteger(duration) ||
    duration < EXAM_MIN_MINUTES ||
    duration > EXAM_MAX_MINUTES;
  const working = start.isPending || retry.isPending || remove.isPending;

  function onDelete() {
    const sure =
      paper.status === "failed" ||
      window.confirm(
        `Delete “${paper.title}”? The questions written from it go too; your results from its exams stay.`,
      );
    if (sure) remove.mutate(paper.id);
  }

  function onStart(event: React.FormEvent) {
    event.preventDefault();
    start.mutate(
      { paperId: paper.id, minutes: duration },
      { onSuccess: (exam) => router.push(`/exams/${exam.id}`) },
    );
  }

  return (
    <Card className="space-y-3 rounded-2xl bg-stone-50 p-4 shadow-none">
      <div className="flex flex-wrap items-start gap-x-3 gap-y-1">
        <div className="min-w-0 flex-1">
          <p dir="auto" className="font-semibold">
            {paper.title}
          </p>
          <p className="truncate text-xs text-stone-500">
            {paper.file_name}
            {paper.pages > 0 &&
              ` · ${paper.pages} ${paper.pages === 1 ? "page" : "pages"}`}
            {" · added "}
            {shortDate(paper.created_at)}
          </p>
        </div>
        <Badge tone={badge.tone}>
          {(paper.status === "reading" || paper.status === "writing") && (
            <Spinner className="size-3" />
          )}
          {badge.label}
        </Badge>
      </div>

      {paper.status === "reading" && (
        <p className="text-sm text-stone-600">
          Reading its questions… This takes about a minute.
        </p>
      )}
      {paper.status === "writing" && (
        <p className="text-sm text-stone-600">
          Writing questions like its own from your slides, and checking their
          answers… {paper.ready_count} of {paper.question_count} ready.
        </p>
      )}
      {paper.status === "failed" && (
        <div className="space-y-2">
          <p className="text-sm text-rose-800">{paper.error}</p>
          <Button
            size="sm"
            variant="secondary"
            disabled={working}
            onClick={() => retry.mutate(paper.id)}
          >
            {retry.isPending ? "Trying again…" : "Try again"}
          </Button>
        </div>
      )}

      {paper.question_count > 0 && paper.status !== "reading" && (
        <PaperDetails paper={paper} />
      )}

      {paper.status === "ready" && missing > 0 && (
        <p className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">
          {missing === 1
            ? "1 of its questions is"
            : `${missing} of its questions are`}{" "}
          about something that isn’t in this course’s files, so{" "}
          {missing === 1 ? "it’s" : "they’re"} left out. Upload the lecture{" "}
          {missing === 1 ? "it’s" : "they’re"} from, then{" "}
          <InlineButton
            disabled={working || busy}
            onClick={() => retry.mutate(paper.id)}
          >
            look again
          </InlineButton>
          .
        </p>
      )}
      {paper.status === "ready" && unwritten > 0 && !busy && (
        <p className="text-sm text-stone-600">
          {unwritten === 1
            ? "1 question couldn’t be written yet"
            : `${unwritten} questions couldn’t be written yet`}{" "}
          (the AI was busy, or its tries didn’t pass the answer check). They’re
          tried again after each exam, or{" "}
          <InlineButton
            disabled={working}
            onClick={() => retry.mutate(paper.id)}
          >
            try now
          </InlineButton>
          .
        </p>
      )}

      {paper.status === "ready" && paper.ready_count > 0 && (
        <form
          onSubmit={onStart}
          className="flex flex-wrap items-end gap-3 border-t border-stone-200 pt-3"
        >
          <label className="block">
            <Label>Time in minutes</Label>
            <Input
              type="number"
              min={EXAM_MIN_MINUTES}
              max={EXAM_MAX_MINUTES}
              step={1}
              value={time}
              onChange={(e) => setMinutes(e.target.value)}
              className="w-28"
            />
          </label>
          <Button
            type="submit"
            disabled={working || badTime || examRunning || examsLeft === 0}
          >
            {start.isPending
              ? "Starting…"
              : `Start an exam like this (${paper.ready_count} ${paper.ready_count === 1 ? "question" : "questions"})`}
          </Button>
          <p className="w-full text-xs text-stone-500">
            {badTime
              ? `Choose ${EXAM_MIN_MINUTES} to ${EXAM_MAX_MINUTES} minutes.`
              : examRunning
                ? "Finish your running exam first."
                : examsLeft === 0
                  ? "You’ve started today’s quizzes and exams. You can start more after midnight."
                  : paper.duration_minutes
                    ? `The time is its share of the paper’s ${paper.duration_minutes} minutes. Same rules as a mock exam: the clock keeps running and it’s handed in when time is up.`
                    : "Same rules as a mock exam: the clock keeps running and it’s handed in when time is up."}
          </p>
        </form>
      )}

      <ErrorNote error={start.error ?? retry.error ?? remove.error} />

      <div className="flex flex-wrap items-center gap-3 text-xs text-stone-500">
        {paper.exams_taken > 0 && (
          <span>
            Taken {paper.exams_taken}{" "}
            {paper.exams_taken === 1 ? "time" : "times"}
          </span>
        )}
        {paper.status === "ready" && paper.busy && (
          <span className="inline-flex items-center gap-1">
            <Spinner className="size-3" /> Writing new questions for next time…
          </span>
        )}
        {!(paper.status === "reading" || paper.status === "writing") && (
          <Button
            size="sm"
            variant="ghost"
            className="ml-auto text-rose-700 hover:bg-rose-50"
            disabled={working}
            onClick={onDelete}
          >
            {remove.isPending ? "Deleting…" : "Delete"}
          </Button>
        )}
      </div>
    </Card>
  );
}

/** What the AI read: the paper's choice questions (number, kind, idea) and
 * how this examiner writes. */
function PaperDetails({ paper }: { paper: PastPaper }) {
  const other = paper.other_questions;
  return (
    <details className="group rounded-lg border border-stone-200 bg-white">
      <summary className="cursor-pointer list-none px-3 py-2 text-sm">
        <span className="font-medium">
          {paper.question_count} choice{" "}
          {paper.question_count === 1 ? "question" : "questions"}
        </span>
        <span className="text-stone-500">
          {other > 0 &&
            ` · ${other} written ${other === 1 ? "one" : "ones"} left out`}
          {paper.duration_minutes
            ? ` · ${paper.duration_minutes} min on paper`
            : ""}
        </span>
        <span className="float-right text-xs font-medium text-brand-700 group-open:hidden">
          Show
        </span>
        <span className="float-right hidden text-xs font-medium text-brand-700 group-open:inline">
          Hide
        </span>
      </summary>
      <div className="space-y-3 border-t border-stone-100 px-3 py-3">
        {paper.style.length > 0 && (
          <div>
            <p className="text-xs font-medium text-stone-600">
              How this exam asks
            </p>
            <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-stone-600">
              {paper.style.map((note, i) => (
                <li key={i} dir="auto">
                  {note}
                </li>
              ))}
            </ul>
          </div>
        )}
        <ol className="divide-y divide-stone-100 text-sm">
          {paper.slots.map((slot, i) => (
            <li key={i} className="flex items-start gap-3 py-2">
              <span className="w-6 shrink-0 pt-0.5 text-right text-xs tabular-nums text-stone-400">
                {slot.number}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block text-xs text-stone-500">
                  {KIND[slot.type]}
                </span>
                <span dir="auto" className="block break-words">
                  {slot.idea}
                </span>
              </span>
              <Badge tone={SLOT_BADGE[slotState(slot)].tone}>
                {SLOT_BADGE[slotState(slot)].label}
              </Badge>
            </li>
          ))}
        </ol>
      </div>
    </details>
  );
}

function InlineButton({
  onClick,
  disabled,
  children,
}: {
  onClick: () => void;
  disabled?: boolean;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className="font-semibold text-brand-700 underline underline-offset-2 hover:text-brand-900 disabled:cursor-not-allowed disabled:text-stone-400 disabled:no-underline"
    >
      {children}
    </button>
  );
}
