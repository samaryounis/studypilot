"use client";

import { useSession } from "@/hooks/useSession";
import { authEnabled, getSupabase } from "@/lib/supabase/client";
import { Button } from "@/components/ui/Button";

export function UserMenu() {
  const { session } = useSession();
  if (!authEnabled || !session) return null;
  return (
    <div className="ml-auto flex items-center gap-3">
      <span className="hidden text-sm text-stone-500 sm:inline">{session.user.email}</span>
      <Button variant="ghost" size="sm" onClick={() => void getSupabase().auth.signOut()}>
        Sign out
      </Button>
    </div>
  );
}
