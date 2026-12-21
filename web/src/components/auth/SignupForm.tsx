"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { ApiError } from "@/lib/api/client";
import { signup } from "@/lib/api/access";
import { authEnabled, getSupabase } from "@/lib/supabase/client";
import { Button } from "@/components/ui/Button";
import { Logo } from "@/components/layout/Logo";
import { Card } from "@/components/ui/Card";
import { Input, Label } from "@/components/ui/Field";

const MIN_PASSWORD = 8;

/**
 * Making an account from the invite link (/signup?code=…). The code comes
 * filled in from the link; after the account is made, it signs straight in.
 */
export function SignupForm() {
  const router = useRouter();
  const params = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState(params.get("code") ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const short = password.length > 0 && password.length < MIN_PASSWORD;

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signup({ email: email.trim(), password, invite_code: code.trim() });
    } catch (e) {
      setBusy(false);
      return setError(e instanceof ApiError ? e.message : "Something went wrong. Try again.");
    }
    const { error: signInError } = await getSupabase().auth.signInWithPassword({
      email: email.trim(),
      password,
    });
    if (signInError) {
      setBusy(false);
      return setError("Your account is ready. Please sign in.");
    }
    router.replace("/");
  }

  return (
    <Card className="w-full max-w-sm">
      <div className="mb-6">
        <Logo />
      </div>
      <form onSubmit={submit} className="space-y-4">
        <div>
          <h1 className="text-lg font-extrabold">Create your account</h1>
          <p className="mt-1 text-sm text-stone-600">
            Ask your slides questions and quiz yourself on them.
          </p>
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
        <label className="block">
          <Label>Password</Label>
          <Input
            type="password"
            autoComplete="new-password"
            required
            minLength={MIN_PASSWORD}
            maxLength={72}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            aria-describedby="password-hint"
          />
          <span
            id="password-hint"
            className={`mt-1 block text-xs ${short ? "text-rose-700" : "text-stone-500"}`}
          >
            At least {MIN_PASSWORD} characters.
          </span>
        </label>
        <label className="block">
          <Label>Invite code</Label>
          <Input
            required
            autoComplete="off"
            value={code}
            onChange={(e) => setCode(e.target.value.toUpperCase())}
            className="font-mono tracking-wider"
          />
        </label>
        {!authEnabled && (
          <p className="text-sm text-amber-800">Sign-up needs Supabase sign-in on this site.</p>
        )}
        {error && (
          <p role="alert" className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-800">
            {error}
          </p>
        )}
        <Button
          type="submit"
          className="w-full"
          disabled={busy || !authEnabled || !email.trim() || short || !password || !code.trim()}
        >
          {busy ? "Creating your account…" : "Create account"}
        </Button>
        <Link
          href="/login"
          className="block text-center text-sm text-brand-700 hover:underline"
        >
          Already have an account? Sign in
        </Link>
      </form>
    </Card>
  );
}
