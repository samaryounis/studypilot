import { useMutation, useQueryClient } from "@tanstack/react-query";
import { deleteMyAccount, exportMyData, updateMe } from "@/lib/api/me";
import { keys } from "@/lib/queryKeys";
import { exportFileName, markAccountDeleted, saveJson } from "@/lib/settings";
import { authEnabled, getSupabase } from "@/lib/supabase/client";

/** Save my name, daily goal or time zone. */
export function useUpdateMe() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: updateMe,
    onSuccess: (me, body) => {
      queryClient.setQueryData(keys.me(), me);
      // A new time zone moves "today" for the streak, stats, plans and reminders.
      if (body.timezone) {
        void queryClient.invalidateQueries({
          predicate: (q) => q.queryKey[0] !== "me",
        });
      }
    },
  });
}

/** Download all my data as a JSON file. */
export function useExportData() {
  return useMutation({
    mutationFn: exportMyData,
    onSuccess: (data) => saveJson(data, exportFileName(data.exported_at)),
  });
}

/** Delete my account, then end the session here (the sign-in page says why). */
export function useDeleteAccount() {
  return useMutation({
    mutationFn: deleteMyAccount,
    onSuccess: async () => {
      markAccountDeleted();
      // "local": the account is gone on the server, so only this browser's
      // copy of the session is left to clear. AuthGate then opens /login.
      if (authEnabled) await getSupabase().auth.signOut({ scope: "local" });
    },
  });
}
