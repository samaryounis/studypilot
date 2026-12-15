"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { useSession } from "@/hooks/useSession";
import { authEnabled } from "@/lib/supabase/client";
import { Loading } from "@/components/ui/Feedback";

/** Signed-in pages only: anyone else is sent to /login. */
export function AuthGate({ children }: { children: React.ReactNode }) {
  const { session, loading } = useSession();
  const router = useRouter();
  const queryClient = useQueryClient();
  const signedOut = authEnabled && !loading && !session;

  useEffect(() => {
    if (signedOut) {
      queryClient.clear(); // don't leave one user's data in memory for the next
      router.replace("/login");
    }
  }, [signedOut, router, queryClient]);

  if (!authEnabled) return <>{children}</>;
  if (loading || !session) return <Loading label="Checking your sign-in…" />;
  return <>{children}</>;
}
