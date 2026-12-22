import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  acceptItem,
  deleteChatImport,
  dismissItem,
  getGroup,
  importChat,
  restoreItem,
  type RangeDays,
  summarize,
} from "@/lib/api/group";
import type { GroupState } from "@/lib/api/types";
import { keys } from "@/lib/queryKeys";

/** The Group tab: the chat imported for this course and its latest summary. */
export function useGroup(courseId: string) {
  return useQuery({
    queryKey: keys.group(courseId),
    queryFn: () => getGroup(courseId),
  });
}

export function useGroupActions(courseId: string) {
  const queryClient = useQueryClient();
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: keys.group(courseId) });
  const refreshAll = () => {
    refresh();
    queryClient.invalidateQueries({ queryKey: ["planner"] }); // an item became an event or task
  };

  return {
    importChat: useMutation({
      mutationFn: (input: { file: File } | { text: string }) =>
        importChat(courseId, input),
      onSuccess: refresh,
    }),
    deleteChat: useMutation({
      mutationFn: deleteChatImport,
      onSuccess: refresh,
    }),
    summarize: useMutation({
      mutationFn: (days: RangeDays) => summarize(courseId, days),
      onSuccess: (summary) => {
        // Show it at once; the count of summaries left comes with the refetch.
        queryClient.setQueryData<GroupState>(keys.group(courseId), (old) =>
          old ? { ...old, summary } : old,
        );
        refresh();
      },
    }),
    accept: useMutation({ mutationFn: acceptItem, onSuccess: refreshAll }),
    dismiss: useMutation({ mutationFn: dismissItem, onSuccess: refresh }),
    restore: useMutation({ mutationFn: restoreItem, onSuccess: refresh }),
  };
}
