"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { takeNextAfterSignIn } from "@/lib/auth";
import { forgetAccountDeleted } from "@/lib/settings";
import { authEnabled, getSupabase } from "@/lib/supabase/client";
import { Loading } from "@/components/ui/Feedback";

/** Where the email link lands. Supabase exchanges the link's one-time code for
 *  a session when the client starts; we wait for that, then go home (or to
 *  /set-password when the user asked for the link to choose a password). */
export function AuthCallback() {
  const router = useRouter();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!authEnabled) return router.replace("/");
    void getSupabase()
      .auth.getSession()
      .then(({ data }) =>
        data.session
          ? (forgetAccountDeleted(), router.replace(takeNextAfterSignIn()))
          : setFailed(true),
      );
  }, [router]);

  if (failed) {
    return (
      <div className="text-center">
        <p className="text-sm text-stone-600">
          This sign-in link has expired or was opened in a different browser.
        </p>
        <Link
          href="/login"
          className="mt-3 inline-block text-sm text-brand-700 hover:underline"
        >
          Back to sign in
        </Link>
      </div>
    );
  }
  return <Loading label="Signing you in…" />;
}
