"use client";

import Link from "next/link";
import { useState } from "react";
import { useExam } from "@/hooks/useExam";
import { useHeartbeat } from "@/hooks/useHeartbeat";
import type { Exam, ExamAnswerSave, ExamItem } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { firstOpen, isAnswered, pickOption } from "@/lib/exam";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { Modal } from "@/components/ui/Modal";
import { QuizTimer } from "@/components/study/QuizTimer";
import { ExamResults } from "./ExamResults";

const TYPE_HINT: Record<ExamItem["type"], string> = {
  mcq: "Pick one answer.",
  true_false: "True or false?",
  multi: "More than one answer is right. Pick all that apply.",
};

/** The exam page: the sitting while it runs, the results once graded. */
export function ExamRunner({ examId }: { examId: string }) {
  const run = useExam(examId);
  useHeartbeat(run.exam?.course_id, Boolean(run.exam));

  if (run.query.isPending) return <Loading />;
  if (run.query.isError) return <ErrorNote error={run.query.error} />;
  const exam = run.exam!;
  if (exam.status === "graded") return <ExamResults exam={exam} />;
  return <ExamSheet exam={exam} run={run} />;
}

type Run = ReturnType<typeof useExam>;

/** One question at a time, the numbers on the side to jump around, flags to
 * come back to, and one Submit. Opens at the first question not answered. */
function ExamSheet({ exam, run }: { exam: Exam; run: Run }) {
  const [index, setIndex] = useState(() => firstOpen(exam.items));
  const [confirming, setConfirming] = useState(false);
  const items = exam.items;
  const item = items[Math.min(index, items.length - 1)];
  const answered = items.filter(isAnswered).length;
  const flagged = items.filter((i) => i.flagged).length;
  const handingIn = run.submit.isPending;

  const state = (i: ExamItem): ExamAnswerSave => ({
    selected_index: i.selected_index,
    selected_indexes: i.selected_indexes,
    flagged: i.flagged,
  });
  const go = (to: number) =>
    setIndex(Math.max(0, Math.min(items.length - 1, to)));

  return (
    <div className="mx-auto max-w-4xl">
      <Link
        href={`/courses/${exam.course_id}?tab=exam`}
        className="text-sm text-stone-500 hover:text-stone-800"
      >
        ← Course
      </Link>
      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-2">
        <h1 className="mr-auto min-w-0 text-xl font-semibold tracking-tight">
          Mock exam
          {exam.paper_title && (
            <span
              dir="auto"
              className="block truncate text-sm font-normal text-stone-500"
            >
              Like {exam.paper_title}
            </span>
          )}
        </h1>
        <SaveState saving={run.saving} failed={run.saveError !== null} />
        <QuizTimer
          deadlineAt={exam.ends_at}
          serverTime={exam.server_time}
          loadedAt={run.loadedAt}
          limitSec={exam.duration_minutes * 60}
          onTimeUp={run.timeUp}
        />
        <Button
          size="sm"
          onClick={() => setConfirming(true)}
          disabled={handingIn}
        >
          Submit
        </Button>
      </div>
      <p className="mt-1 text-sm text-stone-500">
        {answered} of {items.length} answered
        {flagged > 0 && ` · ${flagged} flagged`}
      </p>

      {handingIn && (
        <p className="mt-4 rounded-lg bg-stone-100 px-3 py-2 text-sm text-stone-700">
          Handing in your exam…
        </p>
      )}
      {run.saveError && (
        <p className="mt-4 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
          {run.saveError.message} Your answers stay on this page and save again
          by themselves when the connection is back.
        </p>
      )}
      <div className="mt-2">
        <ErrorNote error={run.submit.error} />
      </div>

      <div className="mt-4 flex flex-col gap-4 lg:flex-row lg:items-start">
        <Card key={item.id} className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-3">
            <p className="text-xs font-semibold text-stone-500">
              Question {item.position} of {items.length}
              <span className="font-normal"> · {item.topic}</span>
            </p>
            <button
              type="button"
              aria-pressed={item.flagged}
              onClick={() =>
                run.save(item.id, { ...state(item), flagged: !item.flagged })
              }
              disabled={handingIn}
              className={cn(
                "shrink-0 rounded-lg px-2 py-1 text-xs font-semibold transition-colors",
                item.flagged
                  ? "bg-amber-100 text-amber-800 hover:bg-amber-200"
                  : "text-stone-500 hover:bg-stone-100",
              )}
            >
              ⚑ {item.flagged ? "Flagged" : "Flag for later"}
            </button>
          </div>
          <p
            dir="auto"
            className="mt-3 whitespace-pre-wrap font-medium leading-relaxed"
          >
            {item.question}
          </p>
          <p
            className={cn(
              "mt-3 text-xs font-semibold",
              item.type === "multi" ? "text-sky-700" : "text-stone-500",
            )}
          >
            {TYPE_HINT[item.type]}
          </p>
          <Options
            item={item}
            disabled={handingIn}
            onPick={(option) =>
              run.save(item.id, { ...state(item), ...pickOption(item, option) })
            }
          />
          {isAnswered(item) && (
            <button
              type="button"
              onClick={() =>
                run.save(item.id, {
                  selected_index: null,
                  selected_indexes: null,
                  flagged: item.flagged,
                })
              }
              disabled={handingIn}
              className="mt-2 text-xs font-medium text-stone-500 hover:text-stone-800"
            >
              Clear my answer
            </button>
          )}

          <div className="mt-5 flex items-center justify-between gap-3 border-t border-stone-100 pt-4">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => go(index - 1)}
              disabled={index === 0}
            >
              ← Previous
            </Button>
            {index < items.length - 1 ? (
              <Button size="sm" onClick={() => go(index + 1)}>
                Next →
              </Button>
            ) : (
              <Button
                size="sm"
                onClick={() => setConfirming(true)}
                disabled={handingIn}
              >
                Review and submit
              </Button>
            )}
          </div>
        </Card>
        <Navigator items={items} current={item.position - 1} onGo={go} />
      </div>

      <p className="mt-6 text-center text-xs text-stone-400">
        A study tool, not an exam proctor. While this exam runs, the tutor and
        quizzes for this course wait.
      </p>

      {confirming && (
        <ConfirmSubmit
          items={items}
          onGo={(to) => {
            go(to);
            setConfirming(false);
          }}
          onSubmit={() => {
            setConfirming(false);
            run.submit.mutate(false);
          }}
          onClose={() => setConfirming(false)}
        />
      )}
    </div>
  );
}

function Options({
  item,
  disabled,
  onPick,
}: {
  item: ExamItem;
  disabled: boolean;
  onPick: (option: number) => void;
}) {
  const multi = item.type === "multi";
  const isOn = (i: number) =>
    multi
      ? (item.selected_indexes ?? []).includes(i)
      : item.selected_index === i;
  return (
    <div
      role={multi ? "group" : "radiogroup"}
      aria-label={multi ? "Choices: pick all that apply" : "Choices"}
      className="mt-2 space-y-2"
    >
      {item.options.map((option, i) => (
        <button
          key={i}
          type="button"
          role={multi ? "checkbox" : "radio"}
          aria-checked={isOn(i)}
          onClick={() => onPick(i)}
          disabled={disabled}
          className={cn(
            "flex w-full items-start gap-3 rounded-lg border px-4 py-3 text-left text-sm transition-colors",
            isOn(i)
              ? "border-brand-500 bg-brand-50"
              : "border-stone-200 hover:border-stone-400",
          )}
        >
          <span
            className={cn(
              "grid size-6 shrink-0 place-items-center border text-xs font-medium",
              multi ? "rounded-md" : "rounded-full",
              isOn(i)
                ? "border-brand-600 bg-brand-600 text-white"
                : "border-stone-300",
            )}
          >
            {multi && isOn(i) ? "✓" : String.fromCharCode(65 + i)}
          </span>
          <span dir="auto">{option}</span>
        </button>
      ))}
    </div>
  );
}

/** The question numbers: filled when answered, a dot when flagged. */
function Navigator({
  items,
  current,
  onGo,
}: {
  items: ExamItem[];
  current: number;
  onGo: (index: number) => void;
}) {
  return (
    <nav
      aria-label="Questions"
      className="rounded-card bg-white p-4 lg:sticky lg:top-4 lg:w-60"
    >
      <p className="text-xs font-semibold text-stone-600">Questions</p>
      <ol className="mt-2 grid grid-cols-8 gap-1.5 sm:grid-cols-10 lg:grid-cols-5">
        {items.map((it, i) => {
          const done = isAnswered(it);
          return (
            <li key={it.id}>
              <button
                type="button"
                onClick={() => onGo(i)}
                aria-current={i === current ? "step" : undefined}
                aria-label={`Question ${it.position}${done ? ", answered" : ""}${it.flagged ? ", flagged" : ""}`}
                className={cn(
                  "relative grid h-8 w-full place-items-center rounded-lg text-xs font-semibold tabular-nums transition-colors",
                  done
                    ? "bg-brand-600 text-white hover:bg-brand-700"
                    : "border border-stone-300 text-stone-600 hover:border-stone-500",
                  i === current && "ring-2 ring-brand-400 ring-offset-1",
                )}
              >
                {it.position}
                {it.flagged && (
                  <span
                    aria-hidden
                    className="absolute -right-1 -top-1 size-2.5 rounded-full border border-white bg-amber-500"
                  />
                )}
              </button>
            </li>
          );
        })}
      </ol>
      <div className="mt-3 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-stone-500">
        <span className="flex items-center gap-1">
          <span aria-hidden className="size-2.5 rounded-sm bg-brand-600" />{" "}
          Answered
        </span>
        <span className="flex items-center gap-1">
          <span aria-hidden className="size-2.5 rounded-full bg-amber-500" />{" "}
          Flagged
        </span>
      </div>
    </nav>
  );
}

function SaveState({ saving, failed }: { saving: boolean; failed: boolean }) {
  return (
    <span aria-live="polite" className="text-xs text-stone-500">
      {failed ? "Not saved yet" : saving ? "Saving…" : "All answers saved"}
    </span>
  );
}

function ConfirmSubmit({
  items,
  onGo,
  onSubmit,
  onClose,
}: {
  items: ExamItem[];
  onGo: (index: number) => void;
  onSubmit: () => void;
  onClose: () => void;
}) {
  const open = items.filter((i) => !isAnswered(i));
  const flagged = items.filter((i) => i.flagged);
  const jump = (list: ExamItem[]) =>
    list.map((it, n) => (
      <span key={it.id}>
        {n > 0 && ", "}
        <button
          type="button"
          onClick={() => onGo(it.position - 1)}
          className="font-semibold text-brand-700 hover:underline"
        >
          {it.position}
        </button>
      </span>
    ));

  return (
    <Modal title="Submit your exam?" onClose={onClose}>
      <p className="text-sm text-stone-700">
        You answered {items.length - open.length} of {items.length} questions.
      </p>
      {open.length > 0 && (
        <p className="mt-2 text-sm text-amber-800">
          Not answered (they count as wrong): {jump(open)}
        </p>
      )}
      {flagged.length > 0 && (
        <p className="mt-2 text-sm text-stone-600">Flagged: {jump(flagged)}</p>
      )}
      <p className="mt-3 text-sm text-stone-500">
        After submitting you can’t change your answers. Your results show right
        away.
      </p>
      <div className="mt-5 flex justify-end gap-2">
        <Button variant="secondary" onClick={onClose}>
          Keep working
        </Button>
        <Button onClick={onSubmit}>Submit exam</Button>
      </div>
    </Modal>
  );
}
