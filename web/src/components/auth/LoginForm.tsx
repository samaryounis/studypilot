"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { callbackUrl, rememberSetPassword } from "@/lib/auth";
import { getSupabase } from "@/lib/supabase/client";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input, Label } from "@/components/ui/Field";

type Mode = "password" | "link" | "sent";

/** Email + password sign-in. The first time (or after forgetting it), the user
 *  asks for an email link instead, which signs them in and leads to
 *  /set-password. Day to day no email is sent, so Supabase's email limit and
 *  "open the link in the same browser" don't get in the way. */
export function LoginForm() {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("password");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function switchTo(next: Mode) {
    setMode(next);
    setError(null);
  }

  async function signIn(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const { error } = await getSupabase().auth.signInWithPassword({
      email: email.trim(),
      password,
    });
    setBusy(false);
    if (!error) return router.replace("/");
    setError(
      error.status === 429
        ? "Too many attempts. Please wait a few minutes and try again."
        : "Wrong email or password. First time here? Use the link below to set a password.",
    );
  }

  async function sendLink(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    rememberSetPassword();
    const { error } = await getSupabase().auth.signInWithOtp({
      email: email.trim(),
      // New accounts are added by the site owner; never create one here.
      options: { emailRedirectTo: callbackUrl(), shouldCreateUser: false },
    });
    setBusy(false);
    if (!error) return setMode("sent");
    setError(
      error.status === 429
        ? "Too many emails. Please wait a while and try again."
        : error.status === 422 || error.status === 400
          ? "This email doesn't have access yet. Ask the site owner to add it."
          : "Couldn't send the email. Check the address and try again.",
    );
  }

  const emailField = (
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
  );
  const errorBox = error && (
    <p
      role="alert"
      className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-800"
    >
      {error}
    </p>
  );

  return (
    <Card className="w-full max-w-sm">
      <div className="mb-5 flex items-center gap-2 font-semibold">
        <span className="grid size-7 place-items-center rounded-lg bg-brand-600 text-xs text-white">
          SP
        </span>
        StudyPilot
      </div>

      {mode === "sent" && (
        <div aria-live="polite">
          <h1 className="text-lg font-semibold">Check your email</h1>
          <p className="mt-2 text-sm text-stone-600">
            We sent a link to <strong>{email}</strong>. Open it in{" "}
            <strong>this browser</strong>, then choose your password.
          </p>
          <Button
            variant="ghost"
            size="sm"
            className="mt-4 -ml-3"
            onClick={() => switchTo("password")}
          >
            Back to sign in
          </Button>
        </div>
      )}

      {mode === "password" && (
        <form onSubmit={signIn} className="space-y-4">
          <h1 className="text-lg font-semibold">Sign in</h1>
          {emailField}
          <label className="block">
            <Label>Password</Label>
            <Input
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          {errorBox}
          <Button
            type="submit"
            className="w-full"
            disabled={busy || !email.trim() || !password}
          >
            {busy ? "Signing in…" : "Sign in"}
          </Button>
          <button
            type="button"
            className="block w-full text-center text-sm text-brand-600 hover:underline"
            onClick={() => switchTo("link")}
          >
            First time here or forgot your password?
          </button>
        </form>
      )}

      {mode === "link" && (
        <form onSubmit={sendLink} className="space-y-4">
          <div>
            <h1 className="text-lg font-semibold">Set your password</h1>
            <p className="mt-1 text-sm text-stone-600">
              We’ll email you a link. Open it in this browser and choose a
              password.
            </p>
          </div>
          {emailField}
          {errorBox}
          <Button
            type="submit"
            className="w-full"
            disabled={busy || !email.trim()}
          >
            {busy ? "Sending…" : "Email me a link"}
          </Button>
          <button
            type="button"
            className="block w-full text-center text-sm text-brand-600 hover:underline"
            onClick={() => switchTo("password")}
          >
            Back to sign in
          </button>
        </form>
      )}
    </Card>
  );
}
