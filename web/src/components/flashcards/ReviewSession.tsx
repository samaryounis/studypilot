"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { useHeartbeat } from "@/hooks/useHeartbeat";
import { useAnswerReview, useReviewDue } from "@/hooks/useReview";
import type { ReviewAnswer, ReviewItem, ReviewRating } from "@/lib/api/types";
import { cn } from "@/lib/cn";

const RATINGS: {
  rating: ReviewRating;
  label: string;
  hint: string;
  style: string;
}[] = [
  {
    rating: "again",
    label: "Again",
    hint: "Forgot it",
    style: "bg-red-50 text-red-800 ring-red-200",
  },
  {
    rating: "hard",
    label: "Hard",
    hint: "Barely",
    style: "bg-amber-50 text-amber-900 ring-amber-200",
  },
  {
    rating: "good",
    label: "Good",
    hint: "Got it",
    style: "bg-emerald-50 text-emerald-900 ring-emerald-200",
  },
  {
    rating: "easy",
    label: "Easy",
    hint: "Too easy",
    style: "bg-sky-50 text-sky-900 ring-sky-200",
  },
];

/** Today's review: cards and missed quiz questions, one at a time. */
export function ReviewSession() {
  const due = useReviewDue();
  const answer = useAnswerReview();
  const [index, setIndex] = useState(0);
  const [done, setDone] = useState(0);
  const shown = due.data?.items[index];
  useHeartbeat(shown?.course_id, Boolean(shown));

  if (due.isPending) return <Loading label="Getting today's review…" />;
  if (due.isError) return <ErrorNote error={due.error} />;

  const items = due.data.items;
  const item = items[index];

  const send = (body: ReviewAnswer) => {
    if (!item) return;
    answer.mutate(
      { itemId: item.id, body },
      {
        onSuccess: () => {
          setDone((d) => d + 1);
          setIndex((i) => i + 1);
        },
      },
    );
  };

  if (!item) {
    const more = due.data.due - items.length;
    return (
      <div className="rounded-2xl bg-white p-8 text-center shadow-sm">
        <p className="text-4xl">🎉</p>
        <h2 className="mt-2 text-xl font-bold text-ink">
          {done > 0 ? "All done for today!" : "Nothing to review today."}
        </h2>
        <p className="mt-1 text-sm text-stone-600">
          {done > 0
            ? `You reviewed ${done} ${done === 1 ? "item" : "items"}. They come back when you're about to forget them.`
            : "Make flashcards from your slides (🃏 in the slide viewer or under a chat answer), or take a quiz: the questions you miss come back here."}
        </p>
        {more > 0 && (
          <Button
            className="mt-4"
            onClick={() => {
              setIndex(0);
              void due.refetch();
            }}
          >
            Review {more} more
          </Button>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3 text-sm text-stone-500">
        <div className="h-2 flex-1 overflow-hidden rounded-full bg-stone-200">
          <div
            className="h-full rounded-full bg-brand-500 transition-[width]"
            style={{ width: `${(index / items.length) * 100}%` }}
          />
        </div>
        <span className="tabular-nums">
          {index + 1} / {items.length}
        </span>
      </div>
      {item.card ? (
        <CardReview
          key={item.id}
          item={item}
          onRate={(rating) => send({ rating })}
          busy={answer.isPending}
        />
      ) : (
        <QuestionReview
          key={item.id}
          item={item}
          onSend={send}
          busy={answer.isPending}
        />
      )}
      <ErrorNote error={answer.error} />
    </div>
  );
}

function Source({ item }: { item: ReviewItem }) {
  if (!item.material_id || !item.file_name) return null;
  return (
    <p className="flex flex-wrap items-center gap-x-2 text-xs text-stone-500">
      <span>{item.course_name}</span>·<span>{item.file_name}</span>
      {item.page && (
        <>
          ·
          <Link
            href={`/materials/${item.material_id}?page=${item.page}`}
            className="font-semibold text-brand-700 hover:underline"
          >
            Slide {item.page} ↗
          </Link>
        </>
      )}
      {item.new && (
        <span className="rounded-full bg-brand-50 px-2 py-0.5 font-semibold text-brand-700">
          New
        </span>
      )}
      {item.item_type === "question" && (
        <span className="rounded-full bg-amber-50 px-2 py-0.5 font-semibold text-amber-800">
          Missed in a quiz
        </span>
      )}
    </p>
  );
}

function Ratings({
  onRate,
  busy,
}: {
  onRate: (r: ReviewRating) => void;
  busy: boolean;
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input, textarea")) return;
      const pick = RATINGS[Number(e.key) - 1];
      if (pick && !busy) onRate(pick.rating);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onRate, busy]);

  return (
    <div>
      <p className="mb-2 text-center text-sm text-stone-500">
        How well did you remember it?
      </p>
      <div className="grid grid-cols-4 gap-2">
        {RATINGS.map((r, i) => (
          <button
            key={r.rating}
            type="button"
            disabled={busy}
            onClick={() => onRate(r.rating)}
            className={cn(
              "rounded-xl px-2 py-2.5 ring-1 transition-[filter] hover:brightness-95 disabled:opacity-50",
              r.style,
            )}
          >
            <span className="block font-bold">{r.label}</span>
            <span className="block text-xs opacity-75">
              {r.hint} <span className="hidden sm:inline">({i + 1})</span>
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}

function useSpace(action: () => void, active: boolean) {
  useEffect(() => {
    if (!active) return;
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input, textarea, button")) return;
      if (e.key === " " || e.key === "Enter") {
        e.preventDefault();
        action();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [action, active]);
}

function CardReview({
  item,
  onRate,
  busy,
}: {
  item: ReviewItem;
  onRate: (r: ReviewRating) => void;
  busy: boolean;
}) {
  const [shown, setShown] = useState(false);
  useSpace(() => setShown(true), !shown);
  const card = item.card!;
  return (
    <div className="space-y-4">
      <div className="rounded-2xl bg-white p-6 shadow-sm sm:p-8">
        <Source item={item} />
        <p className="mt-4 text-xl leading-snug font-bold text-ink" dir="auto">
          {card.front}
        </p>
        {shown && (
          <p
            className="mt-5 border-t border-stone-100 pt-5 text-lg text-stone-700"
            dir="auto"
          >
            {card.back}
          </p>
        )}
      </div>
      {shown ? (
        <Ratings onRate={onRate} busy={busy} />
      ) : (
        <Button className="w-full" onClick={() => setShown(true)}>
          Show answer{" "}
          <span className="hidden font-normal opacity-75 sm:inline">
            (Space)
          </span>
        </Button>
      )}
    </div>
  );
}

/** A missed quiz question: choices are checked here; a short answer is
 * revealed and rated like a card. */
function QuestionReview({
  item,
  onSend,
  busy,
}: {
  item: ReviewItem;
  onSend: (body: ReviewAnswer) => void;
  busy: boolean;
}) {
  const q = item.question!;
  const [picked, setPicked] = useState<number[]>([]);
  const [checked, setChecked] = useState(false);
  const [typed, setTyped] = useState("");
  const choice = q.type !== "short" && q.options;
  const multi = q.type === "multi";
  const right = new Set(
    multi
      ? (q.correct_indexes ?? [])
      : q.correct_index != null
        ? [q.correct_index]
        : [],
  );

  const verdict = (): "correct" | "partially_correct" | "wrong" => {
    const hits = picked.filter((i) => right.has(i)).length;
    if (hits === right.size && picked.length === right.size) return "correct";
    return multi && hits > 0 && hits === picked.length
      ? "partially_correct"
      : "wrong";
  };
  useSpace(() => setChecked(true), q.type === "short" && !checked);

  return (
    <div className="space-y-4">
      <div className="rounded-2xl bg-white p-6 shadow-sm sm:p-8">
        <Source item={item} />
        <p className="mt-4 text-lg leading-snug font-bold text-ink" dir="auto">
          {q.question}
        </p>
        {choice && (
          <ul className="mt-4 space-y-2">
            {q.options!.map((option, i) => {
              const on = picked.includes(i);
              return (
                <li key={i}>
                  <button
                    type="button"
                    disabled={checked}
                    onClick={() => {
                      if (multi)
                        setPicked((p) =>
                          on ? p.filter((x) => x !== i) : [...p, i],
                        );
                      else {
                        setPicked([i]);
                        setChecked(true);
                      }
                    }}
                    dir="auto"
                    className={cn(
                      "w-full rounded-xl border-2 px-4 py-2.5 text-start text-sm",
                      !checked &&
                        (on
                          ? "border-brand-500 bg-brand-50"
                          : "border-stone-200 hover:border-stone-300"),
                      checked &&
                        right.has(i) &&
                        "border-emerald-500 bg-emerald-50",
                      checked &&
                        on &&
                        !right.has(i) &&
                        "border-red-400 bg-red-50",
                      checked &&
                        !on &&
                        !right.has(i) &&
                        "border-stone-200 opacity-60",
                    )}
                  >
                    {multi && <span className="me-2">{on ? "☑" : "☐"}</span>}
                    {option}
                  </button>
                </li>
              );
            })}
          </ul>
        )}
        {q.type === "short" && !checked && (
          <textarea
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            dir="auto"
            rows={3}
            placeholder="Answer in your head or write it here, then show the answer."
            className="mt-4 block w-full resize-none rounded-xl border border-stone-300 p-3 text-sm"
          />
        )}
        {checked && (
          <div
            className="mt-5 space-y-2 border-t border-stone-100 pt-5 text-sm"
            dir="auto"
          >
            {choice ? (
              <p
                className={cn(
                  "font-bold",
                  verdict() === "correct"
                    ? "text-emerald-700"
                    : verdict() === "wrong"
                      ? "text-red-700"
                      : "text-amber-700",
                )}
              >
                {verdict() === "correct"
                  ? "✓ Right!"
                  : verdict() === "wrong"
                    ? "✗ Not quite."
                    : "Partly right."}
              </p>
            ) : (
              <>
                {typed.trim() && (
                  <p className="text-stone-500">You wrote: {typed}</p>
                )}
                <p className="font-semibold text-ink">{q.reference_answer}</p>
              </>
            )}
            {q.explanation && <p className="text-stone-600">{q.explanation}</p>}
          </div>
        )}
      </div>
      {choice && multi && !checked && (
        <Button
          className="w-full"
          disabled={picked.length === 0}
          onClick={() => setChecked(true)}
        >
          Check
        </Button>
      )}
      {choice && checked && (
        <Button
          className="w-full"
          disabled={busy}
          onClick={() => onSend({ verdict: verdict() })}
        >
          Next
        </Button>
      )}
      {q.type === "short" &&
        (checked ? (
          <Ratings onRate={(rating) => onSend({ rating })} busy={busy} />
        ) : (
          <Button className="w-full" onClick={() => setChecked(true)}>
            Show answer
          </Button>
        ))}
    </div>
  );
}
