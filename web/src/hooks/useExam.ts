import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { ApiError } from "@/lib/api/client";
import {
  createExam,
  getExam,
  listExams,
  saveExamAnswer,
  submitExam,
} from "@/lib/api/exams";
import type { Exam, ExamAnswerSave } from "@/lib/api/types";
import { patchQueryData } from "@/lib/queryCache";
import { keys } from "@/lib/queryKeys";
import { refreshUsage } from "./useAccess";
import { refreshProgress } from "./useProgress";

const RETRY_MS = 3000;
const NOT_SAVED =
  "Some answers aren't saved yet. Check your connection, then submit again.";

/** The course's exams, newest first (an exam whose time ran out comes back
 * graded). Re-read on every visit: a running exam may have ended. */
export function useExams(courseId: string) {
  return useQuery({
    queryKey: keys.exams(courseId),
    queryFn: () => listExams(courseId),
    staleTime: 0,
    refetchOnMount: "always",
  });
}

export function useCreateExam() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createExam,
    onSuccess: (exam) => {
      queryClient.setQueryData(keys.exam(exam.id), exam);
      void queryClient.invalidateQueries({
        queryKey: keys.exams(exam.course_id),
      });
      refreshUsage(queryClient);
    },
  });
}

/**
 * One exam sitting. Each change (an answer, a flag) shows at once and is
 * saved in the background: per question in order, so the last click is also
 * the server's. A save that fails is tried again every few seconds.
 *
 * submit() waits for the saves, then hands the exam in; timeUp() does the
 * same when the clock reaches 0, and hands in whatever is saved even if the
 * connection is down (the server would hand it in a minute later anyway).
 */
export function useExam(examId: string) {
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: keys.exam(examId),
    queryFn: () => getExam(examId),
    staleTime: 0,
    refetchOnMount: "always",
  });

  // Per question: the newest state not saved yet, and the saves in flight.
  const unsaved = useRef(new Map<string, ExamAnswerSave>());
  const chains = useRef(new Map<string, Promise<void>>());
  const [saving, setSaving] = useState(0);
  const [saveError, setSaveError] = useState<ApiError | null>(null);
  const over = useRef(false); // submitted, or the server said it's over

  function patch(itemId: string, body: ExamAnswerSave) {
    patchQueryData<Exam>(
      queryClient,
      keys.exam(examId),
      (old) =>
        old && {
          ...old,
          items: old.items.map((i) =>
            i.id === itemId ? { ...i, ...body } : i,
          ),
        },
    );
  }

  function send(itemId: string) {
    setSaving((n) => n + 1);
    const previous = chains.current.get(itemId) ?? Promise.resolve();
    const next = previous
      .then(async () => {
        const body = unsaved.current.get(itemId);
        if (body === undefined || over.current) return; // already sent
        try {
          await saveExamAnswer(examId, itemId, body);
          if (unsaved.current.get(itemId) === body)
            unsaved.current.delete(itemId);
          if (unsaved.current.size === 0) setSaveError(null);
        } catch (error) {
          if (error instanceof ApiError && error.status === 409) {
            // Submitted elsewhere, or time is up: show the results.
            over.current = true;
            unsaved.current.clear();
            void queryClient.invalidateQueries({ queryKey: keys.exam(examId) });
            return;
          }
          setSaveError(
            error instanceof ApiError
              ? error
              : new ApiError("network_error", "Couldn't save your answer.", 0),
          );
        }
      })
      .finally(() => setSaving((n) => n - 1));
    chains.current.set(itemId, next);
    return next;
  }

  /** Change one question: its answer and flag, as a whole. */
  function save(itemId: string, body: ExamAnswerSave) {
    if (over.current) return;
    patch(itemId, body);
    unsaved.current.set(itemId, body);
    void send(itemId);
  }

  // Answers that didn't save are sent again until they do.
  useEffect(() => {
    if (!saveError) return;
    const id = setTimeout(() => {
      for (const itemId of unsaved.current.keys()) void send(itemId);
    }, RETRY_MS);
    return () => clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- send only reads refs
  }, [saveError]);

  /** Waits for every save; resolves true when nothing is left unsaved. */
  async function flush(): Promise<boolean> {
    await Promise.all(chains.current.values());
    if (unsaved.current.size) {
      await Promise.all([...unsaved.current.keys()].map(send));
    }
    return unsaved.current.size === 0;
  }

  const submit = useMutation({
    mutationFn: async (byTime: boolean) => {
      const saved = await flush();
      if (!saved && !byTime) throw new ApiError("not_saved", NOT_SAVED, 0);
      over.current = true;
      return submitExam(examId);
    },
    onSuccess: (exam) => {
      queryClient.setQueryData(keys.exam(examId), exam);
      void queryClient.invalidateQueries({
        queryKey: keys.exams(exam.course_id),
      });
      void queryClient.invalidateQueries({ queryKey: keys.reviewCount() });
      void queryClient.invalidateQueries({ queryKey: keys.reviewDue() });
      refreshProgress(queryClient); // the answers count like quiz answers
    },
    onError: () => {
      over.current = false; // still running: answers can change again
    },
  });

  function timeUp() {
    if (submit.isPending || query.data?.status !== "in_progress") return;
    submit.mutate(true);
  }

  // Leaving with answers on their way: the browser asks first.
  const busy = saving > 0 || saveError !== null;
  useEffect(() => {
    if (!busy) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [busy]);

  return {
    query,
    exam: query.data,
    save,
    submit,
    timeUp,
    saving: saving > 0,
    saveError,
    /** When the exam came from the server, to correct the device clock. */
    loadedAt: query.dataUpdatedAt,
  };
}
