"use client";

import { useState } from "react";
import { callbackUrl } from "@/lib/auth";
import { getSupabase } from "@/lib/supabase/client";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input, Label } from "@/components/ui/Field";

/** Email-only sign-in: Supabase emails a one-time link. No password to forget. */
export function LoginForm() {
  const [email, setEmail] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "sent">("idle");
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setState("sending");
    setError(null);
    const { error } = await getSupabase().auth.signInWithOtp({
      email: email.trim(),
      options: { emailRedirectTo: callbackUrl() },
    });
    if (error) {
      setError(
        error.status === 429
          ? "Too many sign-in emails. Please wait a few minutes and try again."
          : "Couldn't send the email. Check the address and try again.",
      );
      setState("idle");
    } else {
      setState("sent");
    }
  }

  return (
    <Card className="w-full max-w-sm">
      <div className="mb-5 flex items-center gap-2 font-semibold">
        <span className="grid size-7 place-items-center rounded-lg bg-brand-600 text-xs text-white">
          SP
        </span>
        StudyPilot
      </div>
      {state === "sent" ? (
        <div aria-live="polite">
          <h1 className="text-lg font-semibold">Check your email</h1>
          <p className="mt-2 text-sm text-stone-600">
            We sent a sign-in link to <strong>{email}</strong>. Open it on this device.
          </p>
          <Button variant="ghost" size="sm" className="mt-4 -ml-3" onClick={() => setState("idle")}>
            Use a different email
          </Button>
        </div>
      ) : (
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <h1 className="text-lg font-semibold">Sign in</h1>
            <p className="mt-1 text-sm text-stone-600">We’ll email you a link. No password needed.</p>
          </div>
          <label className="block">
            <Label>Email</Label>
            <Input
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@university.edu"
            />
          </label>
          {error && (
            <p role="alert" className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-800">
              {error}
            </p>
          )}
          <Button type="submit" className="w-full" disabled={state === "sending" || !email.trim()}>
            {state === "sending" ? "Sending…" : "Email me a sign-in link"}
          </Button>
        </form>
      )}
    </Card>
  );
}
