import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { getInvite, getUsage, newInvite, stopInvite } from "@/lib/api/access";
import type { Invite } from "@/lib/api/types";
import { keys } from "@/lib/queryKeys";

/** Today's questions and quizzes against the daily limits. */
export function useUsage() {
  return useQuery({ queryKey: keys.usage(), queryFn: getUsage });
}

export function refreshUsage(queryClient: QueryClient) {
  void queryClient.invalidateQueries({ queryKey: keys.usage() });
}

/** How many are left today, or null when there is no limit. */
export function left(used: number, limit: number | null): number | null {
  return limit === null ? null : Math.max(0, limit - used);
}

/** The sign-up code (Admin page). */
export function useInvite() {
  return useQuery({ queryKey: keys.invite(), queryFn: getInvite });
}

export function useChangeInvite() {
  const queryClient = useQueryClient();
  const onSuccess = (invite: Invite) => queryClient.setQueryData(keys.invite(), invite);
  return {
    renew: useMutation({ mutationFn: newInvite, onSuccess }),
    stop: useMutation({ mutationFn: stopInvite, onSuccess }),
  };
}
