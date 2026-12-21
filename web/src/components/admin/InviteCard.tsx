"use client";

import { useState } from "react";
import { useChangeInvite, useInvite } from "@/hooks/useAccess";
import { Button } from "@/components/ui/Button";
import { Card, CardTitle } from "@/components/ui/Card";
import { ErrorNote, Loading } from "@/components/ui/Feedback";

/**
 * The sign-up link to share. Whoever opens it can make an account and use the
 * app at once. A new link stops the old one; sign-up can also be turned off.
 */
export function InviteCard() {
  const invite = useInvite();
  const { renew, stop } = useChangeInvite();
  const [copied, setCopied] = useState(false);
  const code = invite.data?.code ?? null;
  // Only drawn once the code has loaded, which happens in the browser.
  const link = code ? `${window.location.origin}/signup?code=${code}` : "";

  async function copy() {
    await navigator.clipboard.writeText(link);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  function onRenew() {
    if (code && !window.confirm("Make a new link? The current link stops working.")) return;
    renew.mutate();
  }

  function onStop() {
    if (!window.confirm("Turn sign-up off? The link stops working. People who joined keep their access.")) return;
    stop.mutate();
  }

  return (
    <Card>
      <CardTitle>Invite link</CardTitle>
      <p className="mt-1 text-sm text-stone-600">
        Send this link to your friends: they make their own account and start at once. Each person
        has a daily limit on questions and quizzes.
      </p>
      {invite.isPending ? (
        <Loading />
      ) : code ? (
        <div className="mt-4 space-y-3">
          <div className="flex flex-col gap-2 sm:flex-row">
            <input
              readOnly
              value={link}
              onFocus={(e) => e.target.select()}
              aria-label="Invite link"
              className="h-11 w-full min-w-0 flex-1 rounded-[14px] border-2 border-stone-200 bg-stone-50 px-3.5 font-mono text-sm"
            />
            <Button onClick={() => void copy()}>{copied ? "Copied ✓" : "Copy link"}</Button>
          </div>
          <p className="text-xs text-stone-500">
            Code: <span className="font-mono font-semibold text-ink">{code}</span>
          </p>
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" size="sm" onClick={onRenew} disabled={renew.isPending}>
              New link
            </Button>
            <Button variant="ghost" size="sm" onClick={onStop} disabled={stop.isPending}>
              Turn sign-up off
            </Button>
          </div>
        </div>
      ) : (
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <p className="text-sm text-stone-500">Sign-up is off: only people you add below can join.</p>
          <Button onClick={onRenew} disabled={renew.isPending}>
            {renew.isPending ? "Making…" : "Make an invite link"}
          </Button>
        </div>
      )}
      <div className="mt-3">
        <ErrorNote error={invite.error ?? renew.error ?? stop.error} />
      </div>
    </Card>
  );
}
