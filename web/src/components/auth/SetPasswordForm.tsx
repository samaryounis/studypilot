"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { MIN_PASSWORD_LENGTH } from "@/lib/auth";
import { useSession } from "@/hooks/useSession";
import { getSupabase } from "@/lib/supabase/client";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input, Label } from "@/components/ui/Field";
import { Loading } from "@/components/ui/Feedback";

/** Choose (or change) the password of the signed-in user. Reached from the
 *  email link, or from "Change password" in the header. */
export function SetPasswordForm() {
  const router = useRouter();
  const { session, loading } = useSession();
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !session) router.replace("/login");
  }, [loading, session, router]);

  if (loading || !session) return <Loading label="Loading…" />;

  const tooShort = password.length < MIN_PASSWORD_LENGTH;
  const mismatch = confirm.length > 0 && confirm !== password;

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (tooShort || confirm !== password) return;
    setBusy(true);
    setError(null);
    const { error } = await getSupabase().auth.updateUser({ password });
    setBusy(false);
    if (!error) return router.replace("/");
    setError(
      error.code === "same_password"
        ? "That's already your password. Choose a different one, or skip."
        : error.code === "weak_password"
          ? "That password is too easy to guess. Try a longer one."
          : "Couldn't save the password. Please try again.",
    );
  }

  return (
    <Card className="w-full max-w-sm">
      <form onSubmit={onSubmit} className="space-y-4">
        <div>
          <h1 className="text-lg font-semibold">Choose a password</h1>
          <p className="mt-1 text-sm text-stone-600">
            For <strong>{session.user.email}</strong>. Next time, sign in with
            it. No email needed.
          </p>
        </div>
        <label className="block">
          <Label>New password</Label>
          <Input
            type="password"
            autoComplete="new-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <span className="mt-1 block text-xs text-stone-500">
            At least {MIN_PASSWORD_LENGTH} characters.
          </span>
        </label>
        <label className="block">
          <Label>Confirm password</Label>
          <Input
            type="password"
            autoComplete="new-password"
            required
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
          />
          {mismatch && (
            <span className="mt-1 block text-xs text-rose-700">
              Passwords don’t match.
            </span>
          )}
        </label>
        {error && (
          <p
            role="alert"
            className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-800"
          >
            {error}
          </p>
        )}
        <Button
          type="submit"
          className="w-full"
          disabled={busy || tooShort || confirm !== password}
        >
          {busy ? "Saving…" : "Save password"}
        </Button>
        <button
          type="button"
          className="block w-full text-center text-sm text-stone-500 hover:underline"
          onClick={() => router.replace("/")}
        >
          Skip for now
        </button>
      </form>
    </Card>
  );
}
