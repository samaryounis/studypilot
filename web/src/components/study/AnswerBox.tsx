"use client";

import { useEffect, useRef, useState } from "react";
import type { QuizItem } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { Button } from "@/components/ui/Button";
import { Textarea } from "@/components/ui/Field";

type Answer = {
  answer_text?: string;
  selected_index?: number;
  selected_indexes?: number[];
  time_spent_sec?: number;
};

/** Choice buttons for MCQ and true/false, tick boxes for multiple answers,
 * a text box for short answers.
 * Answering moves straight on: results come at the end, on the score page. */
export function AnswerBox({
  item,
  busy,
  isLast,
  onSubmit,
}: {
  item: QuizItem;
  busy: boolean;
  /** The last unanswered question: its button hands the quiz in. */
  isLast: boolean;
  onSubmit: (answer: Answer) => void;
}) {
  // When the question appeared (for the time-to-answer stat). Set in an effect,
  // not during render: render must stay pure, and runs more than once.
  const started = useRef(0);
  useEffect(() => {
    started.current = Date.now();
  }, []);
  const [selected, setSelected] = useState<number | null>(null);
  const [ticked, setTicked] = useState<number[]>([]);
  const multi = item.type === "multi";
  const [text, setText] = useState("");
  const options = item.options ?? null;

  const seconds = () => Math.round((Date.now() - started.current) / 1000);
  const canSubmit = multi
    ? ticked.length > 0
    : options
      ? selected !== null
      : text.trim().length > 0;
  const isOn = (i: number) => (multi ? ticked.includes(i) : selected === i);
  const pick = (i: number) =>
    multi
      ? setTicked((t) =>
          t.includes(i) ? t.filter((x) => x !== i) : [...t, i].sort(),
        )
      : setSelected(i);

  function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!canSubmit) return;
    onSubmit(
      multi
        ? { selected_indexes: ticked, time_spent_sec: seconds() }
        : options
          ? { selected_index: selected!, time_spent_sec: seconds() }
          : { answer_text: text, time_spent_sec: seconds() },
    );
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      {options ? (
        <div
          role={multi ? "group" : "radiogroup"}
          aria-label={multi ? "Choices: pick all that apply" : "Choices"}
          className="space-y-2"
        >
          {multi && (
            <p className="text-xs font-semibold text-sky-700">
              More than one answer is right. Pick all that apply.
            </p>
          )}
          {options.map((option, i) => (
            <button
              key={i}
              type="button"
              role={multi ? "checkbox" : "radio"}
              aria-checked={isOn(i)}
              onClick={() => pick(i)}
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
      ) : (
        <Textarea
          dir="auto"
          rows={4}
          maxLength={4000}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Write your answer in your own words…"
          aria-label="Your answer"
        />
      )}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={!canSubmit || busy}>
          {busy ? "Saving…" : isLast ? "Submit quiz" : "Next question"}
        </Button>
        <Button
          type="button"
          variant="ghost"
          disabled={busy}
          onClick={() =>
            onSubmit({ answer_text: "I don't know", time_spent_sec: seconds() })
          }
        >
          I don’t know
        </Button>
      </div>
    </form>
  );
}
