import {
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from "@tanstack/react-query";
import {
  createReviewQuiz,
  getCourseProgress,
  getStreak,
} from "@/lib/api/progress";
import { keys } from "@/lib/queryKeys";

/** Mastery, its change this week, and the slides to review, for one course. */
export function useCourseProgress(courseId: string) {
  return useQuery({
    queryKey: keys.progress(courseId),
    queryFn: () => getCourseProgress(courseId),
  });
}

/** The study streak, the longest one, today so far and the last seven days. */
export function useStreak(enabled = true) {
  return useQuery({ queryKey: keys.streak(), queryFn: getStreak, enabled });
}

/** "Quiz me on these": a quiz of the questions missed last time. */
export function useReviewQuiz() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createReviewQuiz,
    onSuccess: () =>
      void queryClient.invalidateQueries({ queryKey: keys.usage() }),
  });
}

/** After an answer or a question to the tutor, the numbers move. */
export function refreshProgress(queryClient: QueryClient) {
  void queryClient.invalidateQueries({ queryKey: keys.allProgress() });
  void queryClient.invalidateQueries({ queryKey: keys.streak() });
  void queryClient.invalidateQueries({ queryKey: keys.stats() });
}
