"use client";

import Link from "next/link";
import { useQuiz } from "@/hooks/useQuiz";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { AnswerBox } from "./AnswerBox";
import { FeedbackCard } from "./FeedbackCard";
import { SessionSummary } from "./SessionSummary";

export function QuizRunner({ quizId, asked }: { quizId: string; asked?: number }) {
  const run = useQuiz(quizId);

  if (run.query.isPending) return <Loading />;
  if (run.query.isError) return <ErrorNote error={run.query.error} />;
  const quiz = run.quiz!;

  const back = (
    <Link href={`/courses/${quiz.course_id}?tab=quiz`} className="text-sm text-stone-500 hover:text-stone-800">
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
      <div className="mt-2 flex items-center justify-between">
        <h1 className="text-xl font-semibold tracking-tight">Quiz</h1>
        <span className="text-sm text-stone-500">
          Question {Math.min(position, run.total)} of {run.total}
        </span>
      </div>
      <Progress done={run.answeredCount} total={run.total} />
      {asked && run.total < asked && run.answeredCount === 0 && (
        <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
          You asked for {asked} questions. These slides had enough material for {run.total}{" "}
          different ones, so that’s how many you got.
        </p>
      )}

      <div className="mt-6 space-y-4">
        {run.current && (
          <Card>
            <p dir="auto" className="whitespace-pre-wrap font-medium leading-relaxed">
              {run.current.question}
            </p>
            <div className="mt-4">
              {run.feedback ? (
                <FeedbackCard
                  feedback={run.feedback}
                  isLast={run.isLast}
                  onNext={run.isLast ? () => run.finish.mutate() : run.next}
                  busy={run.finish.isPending}
                />
              ) : (
                <AnswerBox
                  key={run.current.id}
                  item={run.current}
                  busy={run.submit.isPending}
                  onSubmit={(answer) => run.submit.mutate({ quiz_item_id: run.current!.id, ...answer })}
                />
              )}
            </div>
          </Card>
        )}

        {!run.current && (
          <Card className="text-center">
            <p className="text-sm text-stone-600">You answered every question.</p>
            <Button className="mt-4" onClick={() => run.finish.mutate()} disabled={run.finish.isPending}>
              See my score
            </Button>
          </Card>
        )}
        <ErrorNote error={run.submit.error ?? run.finish.error} />
      </div>
    </div>
  );
}

function Progress({ done, total }: { done: number; total: number }) {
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
