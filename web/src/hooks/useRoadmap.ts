import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { completeTopic, getRoadmap } from "@/lib/api/roadmap";
import { keys } from "@/lib/queryKeys";

const BUILDING_POLL_MS = 4000;

/** The course's topics in order, with this student's progress on each.
 * While a file is still being organized into topics, it asks again every
 * few seconds, so the topics appear without a reload. */
export function useRoadmap(courseId: string) {
  return useQuery({
    queryKey: keys.roadmap(courseId),
    queryFn: () => getRoadmap(courseId),
    refetchInterval: (query) => (query.state.data?.building ? BUILDING_POLL_MS : false),
  });
}

export function useMarkTopicDone(courseId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ topicId, completed }: { topicId: string; completed: boolean }) =>
      completeTopic(topicId, completed),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: keys.roadmap(courseId) }),
  });
}
