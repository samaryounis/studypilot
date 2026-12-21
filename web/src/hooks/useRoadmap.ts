import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  completeTopic,
  deleteTopic,
  getRoadmap,
  mergeTopics,
  rebuildRoadmap,
  reorderTopics,
  splitTopic,
  updateTopic,
} from "@/lib/api/roadmap";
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

/** One mutation per admin edit; each refreshes the roadmap when done. */
export function useRoadmapEdits(courseId: string) {
  const queryClient = useQueryClient();
  const onSuccess = () => queryClient.invalidateQueries({ queryKey: keys.roadmap(courseId) });
  return {
    rename: useMutation({
      mutationFn: (v: { topicId: string; name: string; summary: string }) =>
        updateTopic(v.topicId, { name: v.name, summary: v.summary }),
      onSuccess,
    }),
    remove: useMutation({ mutationFn: deleteTopic, onSuccess }),
    merge: useMutation({
      mutationFn: (v: { topicId: string; withTopicId: string }) =>
        mergeTopics(v.topicId, v.withTopicId),
      onSuccess,
    }),
    split: useMutation({
      mutationFn: (v: { topicId: string; atPage: number; name: string }) =>
        splitTopic(v.topicId, v.atPage, v.name),
      onSuccess,
    }),
    reorder: useMutation({
      mutationFn: (topicIds: string[]) => reorderTopics(courseId, topicIds),
      onSuccess,
    }),
    rebuild: useMutation({ mutationFn: () => rebuildRoadmap(courseId), onSuccess }),
  };
}
