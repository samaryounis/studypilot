"use client";

import { useState } from "react";
import type { AnswerFeedback, Citation, Verdict } from "@/lib/api/types";
import { pageLabel, percent, verdictLabel } from "@/lib/format";
import { Badge, type Tone } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { SlideDialog } from "@/components/viewer/SlideDialog";

export const VERDICT_TONE: Record<Verdict, Tone> = {
  correct: "good",
  partially_correct: "partial",
  wrong: "bad",
};

export function FeedbackCard({
  feedback,
  isLast,
  onNext,
  busy,
}: {
  feedback: AnswerFeedback;
  isLast: boolean;
  onNext: () => void;
  busy: boolean;
}) {
  return (
    <div className="space-y-3" aria-live="polite">
      <div className="flex items-center gap-2">
        <Badge tone={VERDICT_TONE[feedback.verdict]}>
          {verdictLabel(feedback.verdict)}
        </Badge>
        <span className="text-sm text-stone-500">
          {percent(feedback.score)}
        </span>
      </div>
      {feedback.explanation && (
        <p dir="auto" className="text-sm leading-relaxed text-stone-700">
          {feedback.explanation}
        </p>
      )}
      <div className="rounded-lg bg-stone-50 px-3 py-2">
        <p className="text-xs font-medium text-stone-500">Model answer</p>
        <p dir="auto" className="mt-0.5 whitespace-pre-wrap text-sm">
          {feedback.correct_answer}
        </p>
      </div>
      {feedback.missing_points.length > 0 && (
        <div>
          <p className="text-xs font-medium text-stone-500">You missed</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-stone-700">
            {feedback.missing_points.map((point, i) => (
              <li key={i} dir="auto">
                {point}
              </li>
            ))}
          </ul>
        </div>
      )}
      {feedback.citation && <ReviewSlide citation={feedback.citation} />}
      <div className="pt-1">
        <Button onClick={onNext} disabled={busy}>
          {isLast ? (busy ? "Scoring…" : "See my score") : "Next question"}
        </Button>
      </div>
    </div>
  );
}

/** Opens the source slide over the quiz (not a new tab or page), so the quiz
 * is exactly where it was when the window closes. */
export function ReviewSlide({
  citation,
  label,
}: {
  citation: Citation;
  label?: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="inline-block text-start text-sm text-brand-600 hover:underline"
      >
        {label ?? (
          <>
            Review {citation.file_name}, {pageLabel(citation.page_start, citation.page_end)} →
          </>
        )}
      </button>
      {open && <SlideDialog citation={citation} onClose={() => setOpen(false)} />}
    </>
  );
}
