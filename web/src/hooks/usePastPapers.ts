import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  deletePastPaper,
  listPastPapers,
  retryPastPaper,
  startPaperExam,
  uploadPastPaper,
} from "@/lib/api/pastPapers";
import { isPaperBusy } from "@/lib/pastPapers";
import { keys } from "@/lib/queryKeys";
import { refreshUsage } from "./useAccess";

const POLL_MS = 3000;

/** The course's old exams, newest first. Polls every 3 s while the AI reads
 * one or writes its questions. */
export function usePastPapers(courseId: string) {
  return useQuery({
    queryKey: keys.pastPapers(courseId),
    queryFn: () => listPastPapers(courseId),
    refetchInterval: (query) =>
      query.state.data?.some(isPaperBusy) ? POLL_MS : false,
  });
}

function useRefresh(courseId: string) {
  const queryClient = useQueryClient();
  return () =>
    queryClient.invalidateQueries({ queryKey: keys.pastPapers(courseId) });
}

export function useUploadPastPaper(courseId: string) {
  const refresh = useRefresh(courseId);
  return useMutation({
    mutationFn: (files: File[]) => uploadPastPaper(courseId, files),
    onSuccess: refresh, // starts the polling, which follows it to "ready"
  });
}

export function useRetryPastPaper(courseId: string) {
  const refresh = useRefresh(courseId);
  return useMutation({ mutationFn: retryPastPaper, onSuccess: refresh });
}

export function useDeletePastPaper(courseId: string) {
  const refresh = useRefresh(courseId);
  return useMutation({ mutationFn: deletePastPaper, onSuccess: refresh });
}

export function useStartPaperExam(courseId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ paperId, minutes }: { paperId: string; minutes: number }) =>
      startPaperExam(paperId, { duration_minutes: minutes }),
    onSuccess: (exam) => {
      queryClient.setQueryData(keys.exam(exam.id), exam);
      void queryClient.invalidateQueries({ queryKey: keys.exams(courseId) });
      // New questions for next time are being written now.
      void queryClient.invalidateQueries({
        queryKey: keys.pastPapers(courseId),
      });
      refreshUsage(queryClient);
    },
  });
}
