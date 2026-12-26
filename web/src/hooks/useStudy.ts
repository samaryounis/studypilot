import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { ApiError } from "@/lib/api/client";
import {
  advanceSession,
  completeSection,
  endSession,
  getStudySession,
  listOpenSessions,
  startStudy,
} from "@/lib/api/study";
import type { StudySession } from "@/lib/api/types";
import { keys } from "@/lib/queryKeys";
import { refreshUsage } from "./useAccess";
import { refreshProgress } from "./useProgress";

/** Study sessions she can go back to, the latest first. */
export function useOpenSessions() {
  return useQuery({
    queryKey: keys.openStudySessions(),
    queryFn: listOpenSessions,
  });
}

/** Starts a path through a course and opens it. An open session in the same
 * course ends: the new one takes its place. */
export function useStartStudy() {
  const queryClient = useQueryClient();
  const router = useRouter();
  return useMutation({
    mutationFn: startStudy,
    onSuccess: (session) => {
      // Every cached session may have changed (the replaced one ended).
      void queryClient.invalidateQueries({ queryKey: ["study"] });
      queryClient.setQueryData(keys.studySession(session.id), session);
      router.push(`/study/${session.id}`);
    },
  });
}

/**
 * One study session: where it is, and its three steps (I finished this
 * section, next section, end). The server keeps the state, so the session is
 * always re-read when the page opens: coming back shows where it really is.
 * A 409 means another tab moved it on; the page catches up.
 */
export function useStudySession(sessionId: string) {
  const queryClient = useQueryClient();
  const key = keys.studySession(sessionId);
  const query = useQuery({
    queryKey: key,
    queryFn: () => getStudySession(sessionId),
    staleTime: 0,
    refetchOnMount: "always",
  });

  const put = (session: StudySession) => {
    queryClient.setQueryData(key, session);
    void queryClient.invalidateQueries({ queryKey: keys.openStudySessions() });
    refreshProgress(queryClient); // a finished section can finish its topic
  };
  const catchUp = (error: Error) => {
    if (error instanceof ApiError && error.status === 409) {
      void queryClient.invalidateQueries({ queryKey: key });
    }
  };

  const complete = useMutation({
    mutationFn: (sectionId: string) => completeSection(sessionId, sectionId),
    onSuccess: ({ quiz, session }) => {
      if (quiz) queryClient.setQueryData(keys.quiz(quiz.id), quiz);
      put(session);
      refreshUsage(queryClient); // a section quiz counts toward the daily quizzes
    },
    onError: catchUp,
  });

  const advance = useMutation({
    mutationFn: () => advanceSession(sessionId),
    onSuccess: put,
    onError: catchUp,
  });

  const end = useMutation({
    mutationFn: () => endSession(sessionId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: key });
      void queryClient.invalidateQueries({
        queryKey: keys.openStudySessions(),
      });
      refreshProgress(queryClient);
    },
    onError: catchUp,
  });

  return { query, session: query.data, complete, advance, end };
}
