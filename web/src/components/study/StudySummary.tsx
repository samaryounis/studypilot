import Link from "next/link";
import type { StudySession } from "@/lib/api/types";
import { minutesLabel } from "@/lib/study";
import { buttonStyles } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ScoreRing, scoreTone } from "./ScoreRing";

/** The end of a session: how it went, the topics to go over again, and
 * what to do next. */
export function StudySummary({ session }: { session: StudySession }) {
  const summary = session.summary;
  const roadmap = `/courses/${session.course_id}?tab=roadmap`;
  if (!summary) return null;
  const finished = summary.sections_done === summary.sections_total;

  return (
    <div className="space-y-4">
      <Card className="flex flex-col items-center text-center">
        <p className="text-sm font-semibold text-stone-500">
          {finished ? "Path finished" : "Session ended"}
        </p>
        {summary.avg_score !== null ? (
          <>
            <div className="mt-2">
              <ScoreRing value={summary.avg_score} />
            </div>
            <p className="mt-1 text-sm font-semibold text-stone-500">
              Average quiz score
            </p>
            <p className="mt-3 text-2xl font-extrabold tracking-[-0.02em]">
              {scoreTone(summary.avg_score).message}
            </p>
          </>
        ) : (
          <p className="mt-3 text-lg font-extrabold">
            {summary.sections_done === 0
              ? "No section finished this time."
              : "No quiz this time."}
          </p>
        )}
        <dl className="mt-4 grid w-full max-w-sm grid-cols-2 gap-3 text-sm">
          <div className="rounded-xl bg-stone-50 px-3 py-2">
            <dt className="text-stone-500">Sections</dt>
            <dd className="font-bold">
              {summary.sections_done} of {summary.sections_total}
            </dd>
          </div>
          <div className="rounded-xl bg-stone-50 px-3 py-2">
            <dt className="text-stone-500">Time studied</dt>
            <dd className="font-bold">{minutesLabel(summary.minutes)}</dd>
          </div>
        </dl>
      </Card>

      {summary.weak_topics.length > 0 && (
        <Card>
          <h2 className="text-sm font-semibold text-stone-700">
            To go over again
          </h2>
          <ul className="mt-2 flex flex-wrap gap-2">
            {summary.weak_topics.map((name) => (
              <li
                key={name}
                dir="auto"
                className="rounded-full bg-amber-50 px-3 py-1 text-sm font-semibold text-amber-900"
              >
                {name}
              </li>
            ))}
          </ul>
        </Card>
      )}

      <Card>
        <h2 className="text-sm font-semibold text-stone-700">Next steps</h2>
        <ul className="mt-2 list-disc space-y-1 ps-5 text-sm text-stone-700">
          {summary.next_steps.map((step) => (
            <li key={step} dir="auto">
              {step}
            </li>
          ))}
        </ul>
        <div className="mt-4 flex flex-wrap gap-2">
          <Link href={roadmap} className={buttonStyles({ size: "sm" })}>
            Back to the roadmap
          </Link>
          {summary.weak_topics.length > 0 && (
            <Link
              href="/review"
              className={buttonStyles({ size: "sm", variant: "secondary" })}
            >
              Open Review
            </Link>
          )}
          {finished && (
            <Link
              href={`/courses/${session.course_id}?tab=exam`}
              className={buttonStyles({ size: "sm", variant: "secondary" })}
            >
              Mock exam
            </Link>
          )}
        </div>
      </Card>
    </div>
  );
}
