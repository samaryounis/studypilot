import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef } from "react";
import { ApiError } from "@/lib/api/client";
import {
  addQuizTime,
  createQuiz,
  finishQuiz,
  getQuiz,
  submitAnswer,
} from "@/lib/api/quizzes";
import type { AnswerSubmit, Quiz } from "@/lib/api/types";
import { keys } from "@/lib/queryKeys";
import { patchQueryData } from "@/lib/queryCache";
import { refreshUsage } from "./useAccess";
import { refreshProgress } from "./useProgress";

const TIME_UP = "Time is up for this quiz."; // the API's message

export function useCreateQuiz() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createQuiz,
    onSuccess: (quiz) => {
      queryClient.setQueryData(keys.quiz(quiz.id), quiz);
      refreshUsage(queryClient);
    },
  });
}

/**
 * One quiz run: the current question, submit() and finish().
 *
 * No result is shown between questions: an answer is saved and the next
 * question comes at once. After the last one the quiz is handed in, and the
 * score page shows every result. The server still grades each answer when it
 * arrives (and keeps it), so a quiz left halfway loses nothing.
 *
 * The quiz is always re-read when the page opens (staleTime 0): coming back
 * must show where the quiz really is, not an older copy.
 */
export function useQuiz(quizId: string) {
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: keys.quiz(quizId),
    queryFn: () => getQuiz(quizId),
    staleTime: 0,
    refetchOnMount: "always",
  });

  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: keys.quiz(quizId) });

  const submit = useMutation({
    mutationFn: (body: AnswerSubmit) => submitAnswer(quizId, body),
    // A reload that started before this answer would land after it and bring
    // the question back as unanswered; stop it first.
    onMutate: () => queryClient.cancelQueries({ queryKey: keys.quiz(quizId) }),
    onError: (error) => {
      if (error instanceof ApiError && error.status === 409) {
        // Time ran out (another tab, a sleeping laptop): hand the quiz in.
        if (error.message === TIME_UP) return finish.mutate();
        // "Already answered" means this screen is behind the server: catch up,
        // which moves on to the next unanswered question.
        void refresh().then(() => submit.reset());
      }
    },
    onSettled: () => {
      if (finishWhenSaved.current) {
        finishWhenSaved.current = false;
        finish.mutate();
      }
    },
    onSuccess: (data, body) => {
      // Mark the item answered in the cache now: the next pending one shows.
      // (patch: the timer keeps measuring from when the quiz was read)
      patchQueryData<Quiz>(
        queryClient,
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
      refreshProgress(queryClient);
      if (data.next_item === null) finish.mutate(); // that was the last one
    },
  });

  const finish = useMutation({
    mutationFn: () => finishQuiz(quizId),
    onSuccess: refresh,
  });

  // Time is up while an answer is on its way: let it count, then hand in.
  const finishWhenSaved = useRef(false);
  function timeUp() {
    if (finish.isPending || query.data?.status === "finished") return;
    if (submit.isPending) finishWhenSaved.current = true;
    else finish.mutate();
  }

  const addTime = useMutation({
    mutationFn: (minutes: number) => addQuizTime(quizId, minutes),
    onSuccess: (time) =>
      queryClient.setQueryData<Quiz>(
        keys.quiz(quizId),
        (old) => old && { ...old, ...time },
      ),
  });

  const quiz: Quiz | undefined = query.data;
  const items = quiz?.items ?? [];
  const current = items.find((i) => i.status === "pending");
  const answeredCount = items.filter((i) => i.status === "answered").length;

  return {
    query,
    quiz,
    current,
    answeredCount,
    total: items.length,
    isLast: items.filter((i) => i.status === "pending").length === 1,
    submit,
    finish,
    timeUp,
    addTime,
    /** When the quiz data came from the server, to correct the device clock. */
    loadedAt: query.dataUpdatedAt,
  };
}
