"use client";

import { useQuiz } from "@/hooks/useQuiz";
import { Button } from "@/components/ui/Button";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { QuizProgress, QuizSteps } from "./QuizRunner";
import { SessionSummary } from "./SessionSummary";

/**
 * The short quiz after a section: the questions one at a time, then the
 * score with every answer, and the button to go on.
 */
export function SectionQuiz({
  quizId,
  title,
  last,
  onNext,
  moving,
  error,
}: {
  quizId: string;
  title: string;
  /** The path's last section: going on shows the summary. */
  last: boolean;
  onNext: () => void;
  moving: boolean;
  error: unknown;
}) {
  const run = useQuiz(quizId);

  if (run.query.isPending) return <Loading label="Getting your quiz…" />;
  if (run.query.isError) return <ErrorNote error={run.query.error} />;
  const quiz = run.quiz!;

  if (quiz.status === "finished") {
    return (
      <div>
        <h2 dir="auto" className="text-lg font-extrabold tracking-tight">
          {title}: your quiz
        </h2>
        <SessionSummary
          quiz={quiz}
          action={
            <div className="mt-4 space-y-2">
              <Button onClick={onNext} disabled={moving}>
                {moving
                  ? "One moment…"
                  : last
                    ? "Finish the session"
                    : "Next section"}
              </Button>
              <ErrorNote error={error} />
            </div>
          }
        />
      </div>
    );
  }

  const position = run.current ? run.current.position : run.total;
  return (
    <div>
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <h2 dir="auto" className="text-lg font-extrabold tracking-tight">
          Quiz: {title}
        </h2>
        <span className="text-sm text-stone-500">
          Question {Math.min(position, run.total)} of {run.total}
        </span>
      </div>
      <p className="mt-1 text-sm text-stone-600">
        A few questions on the slides you just read. You see how you did at the
        end.
      </p>
      <QuizProgress done={run.answeredCount} total={run.total} />
      <QuizSteps run={run} />
    </div>
  );
}
