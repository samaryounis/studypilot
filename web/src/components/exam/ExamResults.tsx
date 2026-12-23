import Link from "next/link";
import type { Exam, ExamItem, TopicScore } from "@/lib/api/types";
import {
  dateTime,
  pageLabel,
  percent,
  points,
  verdictLabel,
} from "@/lib/format";
import { Badge } from "@/components/ui/Badge";
import { buttonStyles } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ReviewSlide, VERDICT_TONE } from "@/components/study/ReviewSlide";
import { ScoreRing, scoreTone } from "@/components/study/ScoreRing";
import { Choices } from "@/components/study/SessionSummary";

/** Results of a graded exam: the score, how each topic went, then every
 * question with your answer, the right one, why, and its slide. */
export function ExamResults({ exam }: { exam: Exam }) {
  const items = exam.items;
  const fraction = exam.pct ?? 0;
  const got = points(items.map((i) => i.result?.score ?? 0));
  const unanswered = items.filter((i) => !i.result?.answered).length;
  const missed = items.filter(
    (i) => i.result?.answered && i.result.verdict !== "correct",
  );
  const toReview = items.filter((i) => i.result?.verdict !== "correct");
  const correct = items.filter((i) => i.result?.verdict === "correct");

  return (
    <div className="mx-auto max-w-2xl">
      <Link
        href={`/courses/${exam.course_id}?tab=exam`}
        className="text-sm text-stone-500 hover:text-stone-800"
      >
        ← Course
      </Link>
      <div className="mt-2 space-y-6">
        <Card className="flex flex-col items-center text-center">
          <p className="text-sm font-semibold text-stone-500">
            Mock exam · {dateTime(exam.started_at)} · {exam.duration_minutes}{" "}
            min
          </p>
          {exam.paper_title && (
            <p dir="auto" className="mt-0.5 text-sm text-stone-500">
              Like {exam.paper_title}
            </p>
          )}
          <div className="mt-2">
            <ScoreRing value={fraction} />
          </div>
          <p className="mt-1 text-sm font-semibold text-stone-500">
            {got} of {exam.max_score} points
          </p>
          <p className="mt-3 text-2xl font-extrabold tracking-[-0.02em]">
            {scoreTone(fraction).message}
          </p>
          {(exam.ended_by === "time" || unanswered > 0) && (
            <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
              {exam.ended_by === "time"
                ? "Time ran out, so the exam was handed in. "
                : ""}
              {unanswered === 1
                ? "1 question wasn’t answered, so it counts as wrong."
                : unanswered > 1
                  ? `${unanswered} questions weren’t answered, so they count as wrong.`
                  : ""}
            </p>
          )}
          {missed.length > 0 && (
            <p className="mt-2 text-sm text-stone-600">
              {missed.length === 1
                ? "The question you missed comes back in Review."
                : `The ${missed.length} questions you missed come back in Review.`}
            </p>
          )}
          <div className="mt-4 flex flex-wrap justify-center gap-2">
            <Link
              href={`/courses/${exam.course_id}?tab=exam`}
              className={buttonStyles()}
            >
              New exam
            </Link>
            <Link
              href={`/courses/${exam.course_id}?tab=roadmap`}
              className={buttonStyles({ variant: "secondary" })}
            >
              Roadmap
            </Link>
          </div>
        </Card>

        {exam.per_topic.length > 0 && <TopicScores topics={exam.per_topic} />}

        {toReview.length > 0 && (
          <ItemList title={`To review (${toReview.length})`} items={toReview} />
        )}
        {correct.length > 0 && (
          <ItemList title={`Correct (${correct.length})`} items={correct} />
        )}
      </div>
    </div>
  );
}

/** A bar per topic, in exam order; the weak ones are easy to spot. */
function TopicScores({ topics }: { topics: TopicScore[] }) {
  return (
    <section>
      <h2 className="mb-3 text-sm font-semibold text-stone-700">By topic</h2>
      <Card className="space-y-3 p-4">
        {topics.map((t) => {
          const { color } = scoreTone(t.pct);
          return (
            <div key={`${t.topic_id}-${t.name}`}>
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span dir="auto" className="min-w-0 truncate font-medium">
                  {t.name}
                </span>
                <span className="shrink-0 tabular-nums text-stone-500">
                  {points([t.score])} / {t.max_score} · {percent(t.pct)}
                </span>
              </div>
              <div
                className="mt-1 h-2 overflow-hidden rounded-full bg-stone-100"
                role="meter"
                aria-label={`${t.name}: ${percent(t.pct)}`}
                aria-valuenow={Math.round(t.pct * 100)}
                aria-valuemin={0}
                aria-valuemax={100}
              >
                <div
                  className="h-full rounded-full"
                  style={{
                    width: `${Math.max(t.pct * 100, 2)}%`,
                    background: color,
                  }}
                />
              </div>
            </div>
          );
        })}
      </Card>
    </section>
  );
}

function ItemList({ title, items }: { title: string; items: ExamItem[] }) {
  return (
    <section>
      <h2 className="mb-3 text-sm font-semibold text-stone-700">{title}</h2>
      <ol className="space-y-3">
        {items.map((item) => (
          <li key={item.id}>
            <ItemResult item={item} />
          </li>
        ))}
      </ol>
    </section>
  );
}

function ItemResult({ item }: { item: ExamItem }) {
  const result = item.result;
  if (!result) return null;
  const multi = item.type === "multi";
  const picked =
    item.selected_indexes ??
    (item.selected_index != null ? [item.selected_index] : []);
  const right = multi
    ? (result.correct_indexes ?? [])
    : [result.correct_index ?? -1];
  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-3">
        <p dir="auto" className="text-sm font-medium">
          {item.position}. {item.question}
        </p>
        {result.answered ? (
          <Badge tone={VERDICT_TONE[result.verdict]}>
            {verdictLabel(result.verdict)}
          </Badge>
        ) : (
          <Badge tone="bad">Not answered</Badge>
        )}
      </div>
      <p className="mt-1 text-xs text-stone-500">{item.topic}</p>
      <div className="mt-3 space-y-2 text-sm">
        <Choices
          options={item.options}
          right={right}
          picked={picked}
          multi={multi}
        />
        {result.explanation && (
          <p dir="auto" className="text-stone-600">
            {result.explanation}
          </p>
        )}
        {result.citation && (
          <ReviewSlide
            citation={result.citation}
            label={`Source: ${result.citation.file_name}, ${pageLabel(
              result.citation.page_start,
              result.citation.page_end,
            )}`}
          />
        )}
      </div>
    </Card>
  );
}
