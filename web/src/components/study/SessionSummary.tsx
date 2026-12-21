import Link from "next/link";
import type { Quiz } from "@/lib/api/types";
import { pageLabel, percent, points, verdictLabel } from "@/lib/format";
import { Badge } from "@/components/ui/Badge";
import { buttonStyles } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ReviewSlide, VERDICT_TONE } from "./FeedbackCard";

export function SessionSummary({ quiz }: { quiz: Quiz }) {
  const toReview = quiz.items.filter((i) => i.result?.verdict !== "correct");
  const correct = quiz.items.filter((i) => i.result?.verdict === "correct");
  const unanswered = quiz.items.filter((i) => !i.result).length;

  return (
    <div className="mt-2 space-y-6">
      <Card className="text-center">
        <p className="text-sm text-stone-500">Your score</p>
        <p className="mt-1 text-5xl font-semibold tracking-tight">
          {points(
            quiz.items.map((i) => i.result?.score ?? 0),
            quiz.items.length,
          )}
        </p>
        <p className="mt-1 text-lg font-medium text-stone-500">{percent(quiz.score)}</p>
        {unanswered > 0 && (
          <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
            {quiz.deadline_at ? "Time ran out. " : ""}
            {unanswered === 1
              ? "1 question wasn’t answered, so it counts as wrong."
              : `${unanswered} questions weren’t answered, so they count as wrong.`}
          </p>
        )}
        <p className="mt-2 text-sm text-stone-600">
          {toReview.length === 0
            ? "Every answer was right. Nice work."
            : `${toReview.length} to review. They come back first in your next quiz.`}
        </p>
        <Link
          href={`/courses/${quiz.course_id}?tab=quiz&material=${quiz.material_ids.join(",")}`}
          className={buttonStyles({ className: "mt-4" })}
        >
          New quiz
        </Link>
      </Card>

      {toReview.length > 0 && (
        <ItemSection title={`To review (${toReview.length})`} items={toReview} showExplanation />
      )}
      {correct.length > 0 && <ItemSection title={`Correct (${correct.length})`} items={correct} />}
    </div>
  );
}

type Item = Quiz["items"][number];

/** Wrong, partly right and skipped questions come first with the
 * explanation; the right ones follow in their own list. */
function ItemSection({
  title,
  items,
  showExplanation = false,
}: {
  title: string;
  items: Item[];
  showExplanation?: boolean;
}) {
  return (
    <section>
      <h2 className="mb-3 text-sm font-semibold text-stone-700">{title}</h2>
      <ol className="space-y-3">
        {items.map((item) => (
          <li key={item.id}>
            <Card className="p-4">
              <div className="flex items-start justify-between gap-3">
                <p dir="auto" className="text-sm font-medium">
                  {item.position}. {item.question}
                </p>
                {item.result ? (
                  <Badge tone={VERDICT_TONE[item.result.verdict]}>{verdictLabel(item.result.verdict)}</Badge>
                ) : (
                  <Badge tone="bad">Not answered</Badge>
                )}
              </div>
              {item.result && (
                <div className="mt-2 space-y-1 text-sm">
                  {item.result.your_answer && (
                    <p className="text-stone-600">
                      <span className="text-stone-400">You: </span>
                      <span dir="auto">{item.result.your_answer}</span>
                    </p>
                  )}
                  <p className="text-stone-600">
                    <span className="text-stone-400">Answer: </span>
                    <span dir="auto">{item.result.correct_answer}</span>
                  </p>
                  {showExplanation && item.result.explanation && (
                    <p dir="auto" className="text-stone-600">
                      <span className="text-stone-400">Why: </span>
                      {item.result.explanation}
                    </p>
                  )}
                  {item.result.citation && (
                    <ReviewSlide
                      citation={item.result.citation}
                      label={pageLabel(item.result.citation.page_start, item.result.citation.page_end)}
                    />
                  )}
                </div>
              )}
            </Card>
          </li>
        ))}
      </ol>
    </section>
  );
}
