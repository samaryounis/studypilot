import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  getAiUsage,
  getMe,
  giveAccess,
  listAllowedUsers,
  removeAccess,
  resetPassword,
} from "@/lib/api/admin";
import { keys } from "@/lib/queryKeys";

/** The signed-in person (is_admin decides whether the Admin page shows). */
export function useMe() {
  return useQuery({ queryKey: keys.me(), queryFn: getMe, staleTime: 5 * 60_000 });
}

export function useAllowedUsers() {
  return useQuery({ queryKey: keys.adminUsers(), queryFn: listAllowedUsers });
}

/** Who used the AI how much over the last `days` days. */
export function useAiUsage(days: number) {
  return useQuery({ queryKey: keys.adminUsage(days), queryFn: () => getAiUsage(days) });
}

export function useGiveAccess() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: giveAccess,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.adminUsers() }),
  });
}

export function useResetPassword() {
  return useMutation({ mutationFn: resetPassword });
}

export function useRemoveAccess() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: removeAccess,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.adminUsers() }),
  });
}
