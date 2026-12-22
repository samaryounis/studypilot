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

/** The Group page: the student's imported group chat and latest summary. */
export function useGroup() {
  return useQuery({ queryKey: keys.group, queryFn: getGroup });
}

export function useGroupActions() {
  const queryClient = useQueryClient();
  const refresh = () => queryClient.invalidateQueries({ queryKey: keys.group });
  const refreshAll = () => {
    refresh();
    queryClient.invalidateQueries({ queryKey: ["planner"] }); // an item became an event or task
  };

  return {
    importChat: useMutation({
      mutationFn: (input: { file: File } | { text: string }) =>
        importChat(input),
      onSuccess: refresh,
    }),
    deleteChat: useMutation({
      mutationFn: deleteChatImport,
      onSuccess: refresh,
    }),
    summarize: useMutation({
      mutationFn: (days: RangeDays) => summarize(days),
      onSuccess: (summary) => {
        // Show it at once; the count of summaries left comes with the refetch.
        queryClient.setQueryData<GroupState>(keys.group, (old) =>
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
