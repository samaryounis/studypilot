import Link from "next/link";
import type { AnswerFeedback, Verdict } from "@/lib/api/types";
import { pageLabel, percent, verdictLabel } from "@/lib/format";
import { Badge, type Tone } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";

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
      {feedback.citation && (
        <Link
          href={feedback.citation.viewer_url}
          target="_blank"
          rel="noopener"
          className="inline-block text-sm text-brand-600 hover:underline"
        >
          Review {feedback.citation.file_name},{" "}
          {pageLabel(feedback.citation.page_start, feedback.citation.page_end)}{" "}
          →
        </Link>
      )}
      <div className="pt-1">
        <Button onClick={onNext} disabled={busy}>
          {isLast ? (busy ? "Scoring…" : "See my score") : "Next question"}
        </Button>
      </div>
    </div>
  );
}
