import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError } from "@/lib/api/client";
import {
  createQuiz,
  finishQuiz,
  getQuiz,
  submitAnswer,
} from "@/lib/api/quizzes";
import type { AnswerFeedback, AnswerSubmit, Quiz } from "@/lib/api/types";
import { keys } from "@/lib/queryKeys";

export function useCreateQuiz() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createQuiz,
    onSuccess: (quiz) => queryClient.setQueryData(keys.quiz(quiz.id), quiz),
  });
}

/**
 * One quiz run: the current question, submit(), the feedback for the last
 * answer, next() to move on, and finish().
 *
 * The feedback stays on screen until the student presses Next, even though the
 * server already moved the item to "answered".
 *
 * The quiz is always re-read when the page opens (staleTime 0): coming back
 * from a slide must show where the quiz really is, not an older copy.
 */
export function useQuiz(quizId: string) {
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: keys.quiz(quizId),
    queryFn: () => getQuiz(quizId),
    staleTime: 0,
    refetchOnMount: "always",
  });
  const [feedback, setFeedback] = useState<{
    itemId: string;
    data: AnswerFeedback;
  } | null>(null);

  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: keys.quiz(quizId) });

  const submit = useMutation({
    mutationFn: (body: AnswerSubmit) => submitAnswer(quizId, body),
    // A reload that started before this answer would land after it and bring
    // the question back as unanswered; stop it first.
    onMutate: () => queryClient.cancelQueries({ queryKey: keys.quiz(quizId) }),
    onError: (error) => {
      // "Already answered" means this screen is behind the server: catch up,
      // which moves on to the next unanswered question.
      if (error instanceof ApiError && error.status === 409) {
        void refresh().then(() => submit.reset());
      }
    },
    onSuccess: (data, body) => {
      setFeedback({ itemId: body.quiz_item_id, data });
      // Mark the item answered in the cache now, so Next never shows it again.
      queryClient.setQueryData<Quiz>(
        keys.quiz(quizId),
        (old) =>
          old && {
            ...old,
            items: old.items.map((i) =>
              i.id === body.quiz_item_id
                ? { ...i, status: "answered" as const }
                : i,
            ),
          },
      );
    },
  });

  const finish = useMutation({
    mutationFn: () => finishQuiz(quizId),
    onSuccess: refresh,
  });

  const quiz: Quiz | undefined = query.data;
  const items = quiz?.items ?? [];
  const current = feedback
    ? items.find((i) => i.id === feedback.itemId)
    : items.find((i) => i.status === "pending");
  const answeredCount = items.filter((i) => i.status === "answered").length;

  function next() {
    setFeedback(null);
    submit.reset();
    void refresh();
  }

  return {
    query,
    quiz,
    current,
    feedback: feedback?.data ?? null,
    answeredCount,
    total: items.length,
    isLast: feedback !== null && feedback.data.next_item === null,
    submit,
    finish,
    next,
  };
}
