"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { left, useUsage } from "@/hooks/useAccess";
import { useMaterials } from "@/hooks/useMaterials";
import { useCreateQuiz } from "@/hooks/useQuiz";
import { Button } from "@/components/ui/Button";
import { Card, CardTitle } from "@/components/ui/Card";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { Input, Label } from "@/components/ui/Field";
import { QuestionTypes, total, type TypeCounts } from "./QuestionTypes";

const toPage = (value: string) => (value ? Number(value) : null);
const MAX_QUESTIONS = 99; // the API allows fewer than 100
const MAX_MINUTES = 24 * 60;
const SUGGESTED_MINUTES = [5, 10, 15, 20, 30, 45, 60, 90, 120];

export function QuizSetup({
  courseId,
  initialMaterialIds = [],
}: {
  courseId: string;
  initialMaterialIds?: string[];
}) {
  const router = useRouter();
  const materials = useMaterials(courseId);
  const create = useCreateQuiz();
  const usage = useUsage();
  const quizzesLeft = usage.data
    ? left(usage.data.quizzes_used, usage.data.quizzes_limit)
    : null;
  const [picked, setPicked] = useState<string[] | null>(
    initialMaterialIds.length ? initialMaterialIds : null,
  );
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [counts, setCounts] = useState<TypeCounts>({
    mcq: 3,
    true_false: 0,
    multi: 0,
  });
  const [minutes, setMinutes] = useState(""); // empty: no time limit

  if (materials.isPending) return <Loading />;
  const ready = materials.data?.filter((m) => m.status === "ready") ?? [];
  if (ready.length === 0) {
    return (
      <p className="text-sm text-stone-500">
        Upload a file in Materials first. You can quiz yourself once it shows
        “Ready”.
      </p>
    );
  }

  // Until the student picks, the first file is ticked. Files that are no
  // longer ready (deleted, failed) drop out of the selection.
  const selected = (picked ?? [ready[0].id]).filter((id) =>
    ready.some((m) => m.id === id),
  );
  const single =
    selected.length === 1 ? ready.find((m) => m.id === selected[0]) : undefined;
  const pageCount = single?.page_count ?? undefined;
  const count = total(counts);
  const tooManyFiles = count > 0 && selected.length > count;
  const limit = minutes.trim() === "" ? null : Number(minutes);
  const badLimit =
    limit !== null &&
    !(Number.isInteger(limit) && limit >= 1 && limit <= MAX_MINUTES);

  function toggle(id: string) {
    setPicked(
      selected.includes(id)
        ? selected.filter((x) => x !== id)
        : [...selected, id],
    );
  }

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    create.mutate(
      {
        // Keep the course's file order, whatever order they were ticked in.
        material_ids: ready
          .filter((m) => selected.includes(m.id))
          .map((m) => m.id),
        // A slide range only makes sense within one file.
        page_from: single ? toPage(from) : null,
        page_to: single ? toPage(to) : null,
        count, // the total; the server works it out from counts too
        counts,
        time_limit_minutes: limit,
      },
      {
        onSuccess: (quiz) => router.push(`/quizzes/${quiz.id}?asked=${count}`),
      },
    );
  }

  return (
    <Card className="max-w-lg p-0 shadow-none">
      <CardTitle>New quiz</CardTitle>
      <p className="mt-1 text-sm text-stone-500">
        Questions only from the slides you pick. Ones you got wrong before come
        back first.
      </p>
      <form onSubmit={onSubmit} className="mt-4 space-y-4">
        <fieldset>
          <div className="mb-1 flex items-center justify-between">
            <legend className="text-xs font-medium text-stone-600">
              Files
            </legend>
            {ready.length > 1 && (
              <button
                type="button"
                className="text-xs font-medium text-brand-700 hover:text-brand-900"
                onClick={() =>
                  setPicked(
                    selected.length === ready.length
                      ? []
                      : ready.map((m) => m.id),
                  )
                }
              >
                {selected.length === ready.length ? "Clear" : "Select all"}
              </button>
            )}
          </div>
          <div className="divide-y divide-stone-100 rounded-lg border border-stone-200">
            {ready.map((m) => (
              <label
                key={m.id}
                className="flex cursor-pointer items-center gap-3 px-3 py-2 text-sm hover:bg-stone-50"
              >
                <input
                  type="checkbox"
                  checked={selected.includes(m.id)}
                  onChange={() => toggle(m.id)}
                  className="size-4 accent-brand-600"
                />
                <span className="flex-1 truncate">{m.file_name}</span>
                {m.page_count ? (
                  <span className="text-xs text-stone-400">
                    {m.page_count} slides
                  </span>
                ) : null}
              </label>
            ))}
          </div>
          {selected.length > 1 && (
            <p className="mt-1 text-xs text-stone-500">
              The questions are shared out between the {selected.length} files
              and mixed.
            </p>
          )}
        </fieldset>

        <div className="grid grid-cols-2 gap-3">
          <label className="block">
            <Label>From slide</Label>
            <Input
              type="number"
              min={1}
              max={pageCount}
              value={single ? from : ""}
              onChange={(e) => setFrom(e.target.value)}
              placeholder="1"
              disabled={!single}
            />
          </label>
          <label className="block">
            <Label>To slide</Label>
            <Input
              type="number"
              min={1}
              max={pageCount}
              value={single ? to : ""}
              onChange={(e) => setTo(e.target.value)}
              placeholder={
                single ? (pageCount ? String(pageCount) : "last") : "all"
              }
              disabled={!single}
            />
          </label>
        </div>
        {!single && selected.length > 1 && (
          <p className="-mt-2 text-xs text-stone-500">
            Slide ranges work with one file. With several files, all their
            slides are used.
          </p>
        )}
        <QuestionTypes
          counts={counts}
          max={MAX_QUESTIONS}
          onChange={setCounts}
        />
        {tooManyFiles && (
          <p className="text-sm text-amber-800">
            Pick at most {count} files for {count} questions, or ask for more
            questions.
          </p>
        )}

        <label className="block">
          <Label>
            Time limit in minutes{" "}
            <span className="font-normal text-stone-400">(optional)</span>
          </Label>
          <Input
            type="number"
            min={1}
            max={MAX_MINUTES}
            step={1}
            list="quiz-minutes"
            value={minutes}
            onChange={(e) => setMinutes(e.target.value)}
            placeholder="No time limit"
            className="max-w-48"
          />
          <datalist id="quiz-minutes">
            {SUGGESTED_MINUTES.map((m) => (
              <option key={m} value={m} />
            ))}
          </datalist>
          <span className="mt-1 block text-xs text-stone-500">
            {limit && !badLimit
              ? `The quiz is handed in by itself after ${limit} minute${limit === 1 ? "" : "s"}. Unanswered questions count as wrong.`
              : "Leave it empty to take as long as you like."}
          </span>
        </label>
        {badLimit && (
          <p className="-mt-2 text-sm text-amber-800">
            The time limit is a whole number of minutes, from 1 to {MAX_MINUTES}{" "}
            (24 hours).
          </p>
        )}
        <ErrorNote error={create.error} />
        {quizzesLeft !== null && (
          <p
            className={`text-sm ${quizzesLeft === 0 ? "text-amber-800" : "text-stone-500"}`}
          >
            {quizzesLeft === 0
              ? "You’ve started today’s quizzes. You can start more after midnight."
              : `${quizzesLeft} ${quizzesLeft === 1 ? "quiz" : "quizzes"} left today.`}
          </p>
        )}
        <Button
          type="submit"
          disabled={
            create.isPending ||
            selected.length === 0 ||
            count === 0 ||
            tooManyFiles ||
            badLimit ||
            quizzesLeft === 0
          }
        >
          {create.isPending
            ? count > 10
              ? "Writing your questions… (a big quiz can take a minute)"
              : "Writing your questions…"
            : "Start quiz"}
        </Button>
      </form>
    </Card>
  );
}
