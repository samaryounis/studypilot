import Link from "next/link";
import type { Quiz } from "@/lib/api/types";
import { pageLabel, points, verdictLabel } from "@/lib/format";
import { Badge } from "@/components/ui/Badge";
import { buttonStyles } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { cn } from "@/lib/cn";
import { ReviewSlide, VERDICT_TONE } from "./ReviewSlide";
import { ScoreRing, scoreTone } from "./ScoreRing";

/** A finished quiz: the score and every answer. `action` replaces the
 * "New quiz" button (a study session goes on to its next section instead). */
export function SessionSummary({
  quiz,
  action,
}: {
  quiz: Quiz;
  action?: React.ReactNode;
}) {
  const toReview = quiz.items.filter((i) => i.result?.verdict !== "correct");
  const correct = quiz.items.filter((i) => i.result?.verdict === "correct");
  const unanswered = quiz.items.filter((i) => !i.result?.answered).length;
  const total = quiz.items.length;
  const got = points(quiz.items.map((i) => i.result?.score ?? 0));
  const fraction = quiz.score ?? (total ? got / total : 0);

  return (
    <div className="mt-2 space-y-6">
      <Card className="flex flex-col items-center text-center">
        <p className="text-sm font-semibold text-stone-500">Your score</p>
        <div className="mt-2">
          <ScoreRing value={fraction} />
        </div>
        <p className="mt-1 text-sm font-semibold text-stone-500">
          {got} of {total} correct
        </p>
        <p className="mt-3 text-2xl font-extrabold tracking-[-0.02em]">
          {scoreTone(fraction).message}
        </p>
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
        {action ?? (
          <Link
            href={`/courses/${quiz.course_id}?tab=quiz&material=${quiz.material_ids.join(",")}`}
            className={buttonStyles({ className: "mt-4" })}
          >
            New quiz
          </Link>
        )}
      </Card>

      {toReview.length > 0 && (
        <ItemSection
          title={`To review (${toReview.length})`}
          items={toReview}
        />
      )}
      {correct.length > 0 && (
        <ItemSection title={`Correct (${correct.length})`} items={correct} />
      )}
    </div>
  );
}

type Item = Quiz["items"][number];
type Result = NonNullable<Item["result"]>;

/** Wrong, partly right and unanswered questions come first, the right ones
 * after. Short on purpose: the answer, marked, and a link to the slide; the
 * slide has the details for anyone who wants them. */
function ItemSection({ title, items }: { title: string; items: Item[] }) {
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
                {item.result?.answered ? (
                  <Badge tone={VERDICT_TONE[item.result.verdict]}>
                    {verdictLabel(item.result.verdict)}
                  </Badge>
                ) : (
                  <Badge tone="bad">Not answered</Badge>
                )}
              </div>
              {item.result && (
                <div className="mt-3 space-y-2 text-sm">
                  {item.options &&
                  (item.result.correct_index != null ||
                    item.result.correct_indexes) ? (
                    <Choices
                      options={item.options}
                      right={
                        item.result.correct_indexes ?? [
                          item.result.correct_index!,
                        ]
                      }
                      picked={
                        item.result.selected_indexes ??
                        (item.result.selected_index != null
                          ? [item.result.selected_index]
                          : [])
                      }
                      multi={!!item.result.correct_indexes}
                    />
                  ) : (
                    <TextAnswer result={item.result} />
                  )}
                  {item.result.citation && (
                    <ReviewSlide
                      citation={item.result.citation}
                      label={`Source: ${item.result.citation.file_name}, ${pageLabel(
                        item.result.citation.page_start,
                        item.result.citation.page_end,
                      )}`}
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

/** The options with the right ones in green (✓) and wrong picks in red (✗).
 * A right answer needs no list: just the answer. Multiple-answer questions
 * mark every right option, picked or missed. */
export function Choices({
  options,
  right,
  picked,
  multi,
}: {
  options: string[];
  right: number[];
  picked: number[];
  multi: boolean;
}) {
  const allRight =
    picked.length === right.length && right.every((i) => picked.includes(i));
  const shown = allRight ? right : options.map((_, i) => i);
  return (
    <ul className="space-y-1.5">
      {shown.map((i) => {
        const isRight = right.includes(i);
        const isWrongPick = picked.includes(i) && !isRight;
        return (
          <li
            key={i}
            className={cn(
              "flex items-start gap-2 rounded-lg border px-3 py-2",
              isRight && "border-emerald-200 bg-emerald-50 text-emerald-900",
              isWrongPick && "border-rose-200 bg-rose-50 text-rose-900",
              !isRight && !isWrongPick && "border-stone-200 text-stone-500",
            )}
          >
            <span aria-hidden className="w-4 shrink-0 font-semibold">
              {isRight ? "✓" : isWrongPick ? "✗" : ""}
            </span>
            <span dir="auto" className="flex-1">
              {options[i]}
            </span>
            {multi && isRight && !picked.includes(i) && (
              <span className="shrink-0 text-xs font-semibold text-emerald-700">
                Missed
              </span>
            )}
            {(isRight || isWrongPick) && (
              <span className="sr-only">
                {isRight
                  ? picked.includes(i)
                    ? "your answer, correct"
                    : "correct answer"
                  : "your answer, wrong"}
              </span>
            )}
          </li>
        );
      })}
    </ul>
  );
}

/** Older written-answer questions: what was written and the right answer. */
function TextAnswer({ result }: { result: Result }) {
  return (
    <div className="space-y-1">
      {result.your_answer && (
        <p
          className="rounded-lg border border-stone-200 px-3 py-2 text-stone-600"
          dir="auto"
        >
          {result.your_answer}
        </p>
      )}
      <p
        className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-emerald-900"
        dir="auto"
      >
        ✓ {result.correct_answer}
      </p>
    </div>
  );
}
