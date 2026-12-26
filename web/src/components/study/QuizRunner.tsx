"use client";

import Link from "next/link";
import { useHeartbeat } from "@/hooks/useHeartbeat";
import { useQuiz } from "@/hooks/useQuiz";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { AnswerBox } from "./AnswerBox";
import { QuizTimer } from "./QuizTimer";
import { SessionSummary } from "./SessionSummary";

export function QuizRunner({
  quizId,
  asked,
}: {
  quizId: string;
  asked?: number;
}) {
  const run = useQuiz(quizId);
  useHeartbeat(run.quiz?.course_id, Boolean(run.quiz));

  if (run.query.isPending) return <Loading />;
  if (run.query.isError) return <ErrorNote error={run.query.error} />;
  const quiz = run.quiz!;

  const back = (
    <Link
      href={`/courses/${quiz.course_id}?tab=quiz`}
      className="text-sm text-stone-500 hover:text-stone-800"
    >
      ← Course
    </Link>
  );

  if (quiz.status === "finished") {
    return (
      <div className="mx-auto max-w-2xl">
        {back}
        <SessionSummary quiz={quiz} />
      </div>
    );
  }

  const position = run.current ? run.current.position : run.total;

  return (
    <div className="mx-auto max-w-2xl">
      {back}
      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-2">
        <h1 className="mr-auto text-xl font-semibold tracking-tight">Quiz</h1>
        <span className="text-sm text-stone-500">
          Question {Math.min(position, run.total)} of {run.total}
        </span>
        {quiz.deadline_at && (
          <QuizTimer
            deadlineAt={quiz.deadline_at}
            serverTime={quiz.server_time}
            loadedAt={run.loadedAt}
            limitSec={quiz.time_limit_sec ?? 0}
            onTimeUp={run.timeUp}
            onAddTime={(minutes) => run.addTime.mutate(minutes)}
            adding={run.addTime.isPending}
            addError={run.addTime.error}
          />
        )}
      </div>
      <QuizProgress done={run.answeredCount} total={run.total} />
      {asked && run.total < asked && run.answeredCount === 0 && (
        <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
          You asked for {asked} questions. These slides had enough material for{" "}
          {run.total} different ones, so that’s how many you got.
        </p>
      )}
      <QuizSteps run={run} />
    </div>
  );
}

/** The questions one at a time; once all are answered, "See my score".
 * Also the quiz after each section of a study session. */
export function QuizSteps({ run }: { run: ReturnType<typeof useQuiz> }) {
  return (
    <div className="mt-6 space-y-4">
      {run.finish.isPending && (
        <p className="rounded-lg bg-stone-100 px-3 py-2 text-sm text-stone-700">
          Handing in your quiz…
        </p>
      )}
      {run.current && (
        <Card>
          <p
            dir="auto"
            className="whitespace-pre-wrap font-medium leading-relaxed"
          >
            {run.current.question}
          </p>
          <div className="mt-4">
            <AnswerBox
              key={run.current.id}
              item={run.current}
              busy={run.submit.isPending || run.finish.isPending}
              isLast={run.isLast}
              onSubmit={(answer) =>
                run.submit.mutate({
                  quiz_item_id: run.current!.id,
                  ...answer,
                })
              }
            />
          </div>
        </Card>
      )}

      {!run.current && !run.finish.isPending && (
        <Card className="text-center">
          <p className="text-sm text-stone-600">You answered every question.</p>
          <Button
            className="mt-4"
            onClick={() => run.finish.mutate()}
            disabled={run.finish.isPending}
          >
            See my score
          </Button>
        </Card>
      )}
      <ErrorNote error={run.submit.error ?? run.finish.error} />
    </div>
  );
}

export function QuizProgress({ done, total }: { done: number; total: number }) {
  return (
    <div
      className="mt-3 h-1.5 overflow-hidden rounded-full bg-stone-200"
      role="progressbar"
      aria-valuenow={done}
      aria-valuemax={total}
    >
      <div
        className="h-full rounded-full bg-brand-600 transition-all"
        style={{ width: `${total ? (done / total) * 100 : 0}%` }}
      />
    </div>
  );
}
