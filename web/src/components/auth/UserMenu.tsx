"use client";

import Link from "next/link";
import { useMe } from "@/hooks/useAdmin";
import { useSession } from "@/hooks/useSession";
import { authEnabled, getSupabase } from "@/lib/supabase/client";
import { Button } from "@/components/ui/Button";

export function UserMenu() {
  const { session } = useSession();
  // Without sign-in (local dev) the only item is the Admin link.
  if (authEnabled && !session) return null;
  return (
    <div className="ml-auto flex items-center gap-3">
      <AdminLink />
      {session && (
        <>
          <span className="hidden text-sm text-stone-500 sm:inline">{session.user.email}</span>
          <Link href="/set-password" className="text-sm text-stone-500 hover:text-stone-800">
            Change password
          </Link>
          <Button variant="ghost" size="sm" onClick={() => void getSupabase().auth.signOut()}>
            Sign out
          </Button>
        </>
      )}
    </div>
  );
}

function AdminLink() {
  const me = useMe();
  if (!me.data?.is_admin) return null;
  return (
    <Link href="/admin" className="text-sm font-medium text-brand-700 hover:text-brand-900">
      Admin
    </Link>
  );
}
