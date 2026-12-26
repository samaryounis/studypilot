"use client";

import { useState } from "react";
import {
  useAllowedUsers,
  useGiveAccess,
  useMe,
  useRemoveAccess,
  useResetPassword,
} from "@/hooks/useAdmin";
import { accessMessage, shortDate } from "@/lib/format";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardTitle } from "@/components/ui/Card";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { Input, Label } from "@/components/ui/Field";
import { AiUsage } from "./AiUsage";
import { InviteCard } from "./InviteCard";

/** Shown once, right after a password was made: the admin sends it on. */
type Credentials = { email: string; password: string };

export function AdminUsers() {
  const me = useMe();
  const users = useAllowedUsers();
  const give = useGiveAccess();
  const reset = useResetPassword();
  const remove = useRemoveAccess();
  const [email, setEmail] = useState("");
  const [credentials, setCredentials] = useState<Credentials | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  if (me.isPending) return <Loading />;
  if (me.data && !me.data.is_admin) {
    return <p className="text-sm text-stone-600">Only the site admin can see this page.</p>;
  }

  function onGive(e: React.FormEvent) {
    e.preventDefault();
    setCredentials(null);
    setNotice(null);
    give.mutate(email.trim(), {
      onSuccess: (result) => {
        setEmail("");
        if (result.temp_password) {
          setCredentials({ email: result.user.email, password: result.temp_password });
        } else {
          setNotice(
            `${result.user.email} already had an account, so their password wasn't changed. ` +
              "They can sign in now. If they forgot it, use Reset password.",
          );
        }
      },
    });
  }

  function onReset(target: string) {
    if (!window.confirm(`Make a new temporary password for ${target}? Their current one stops working.`)) return;
    setCredentials(null);
    setNotice(null);
    reset.mutate(target, {
      onSuccess: (result) => setCredentials({ email: target, password: result.temp_password }),
    });
  }

  function onRemove(target: string) {
    if (!window.confirm(`Take away ${target}'s access? Their courses and chats are kept, and adding them again restores everything.`)) return;
    setCredentials(null);
    setNotice(null);
    remove.mutate(target);
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Admin</h1>
        <p className="mt-1 text-sm text-stone-600">
          Decide who can use StudyPilot: share the invite link, or add someone yourself. No
          emails are sent.
        </p>
      </div>

      <InviteCard />

      <Card>
        <CardTitle>Give someone access</CardTitle>
        <form onSubmit={onGive} className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-end">
          <label className="block flex-1">
            <Label>Email</Label>
            <Input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="friend@example.com"
              autoComplete="off"
            />
          </label>
          <Button type="submit" disabled={give.isPending || !email.trim()}>
            {give.isPending ? "Adding…" : "Give access"}
          </Button>
        </form>
        <div className="mt-3">
          <ErrorNote error={give.error ?? reset.error ?? remove.error} />
        </div>
        {notice && <p className="mt-3 rounded-lg bg-stone-100 px-3 py-2 text-sm">{notice}</p>}
        {credentials && (
          <CredentialsBox credentials={credentials} onDone={() => setCredentials(null)} />
        )}
      </Card>

      <div>
        <h2 className="mb-3 font-semibold">People with access</h2>
        {users.isPending ? (
          <Loading />
        ) : users.isError ? (
          <ErrorNote error={users.error} />
        ) : (
          <div className="overflow-x-auto rounded-xl border border-stone-200 bg-white">
            <table className="w-full text-sm">
              <thead className="bg-stone-50 text-start text-xs text-stone-500">
                <tr>
                  <th className="px-4 py-2 text-start font-medium">Email</th>
                  <th className="px-4 py-2 text-start font-medium">Added</th>
                  <th className="px-4 py-2 text-start font-medium">Last sign-in</th>
                  <th className="px-4 py-2" />
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {users.data.map((u) => (
                  <tr key={u.email}>
                    <td className="px-4 py-3">
                      <span className="me-2">{u.email}</span>
                      {u.is_admin && <Badge>Admin</Badge>}
                      {!u.has_account && <Badge tone="partial">No account yet</Badge>}
                    </td>
                    <td className="px-4 py-3 text-stone-600">
                      {u.is_admin ? "—" : shortDate(u.added_at)}
                    </td>
                    <td className="px-4 py-3 text-stone-600">{shortDate(u.last_sign_in_at)}</td>
                    <td className="px-4 py-3 text-end whitespace-nowrap">
                      {!u.is_admin && (
                        <>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => onReset(u.email)}
                            disabled={reset.isPending}
                          >
                            Reset password
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => onRemove(u.email)}
                            disabled={remove.isPending}
                            className="text-rose-700 hover:bg-rose-50 hover:text-rose-800"
                          >
                            Remove
                          </Button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <AiUsage />
    </div>
  );
}

function CredentialsBox({ credentials, onDone }: { credentials: Credentials; onDone: () => void }) {
  const [copied, setCopied] = useState(false);
  const message = accessMessage(window.location.origin, credentials.email, credentials.password);

  async function copy() {
    await navigator.clipboard.writeText(message);
    setCopied(true);
  }

  return (
    <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm">
      <p className="font-medium text-emerald-900">
        Send this to {credentials.email}. It’s shown only now.
      </p>
      <pre className="mt-2 whitespace-pre-wrap rounded-lg bg-white p-3 font-sans text-stone-800">
        {message}
      </pre>
      <div className="mt-3 flex gap-2">
        <Button size="sm" onClick={() => void copy()}>
          {copied ? "Copied" : "Copy message"}
        </Button>
        <Button size="sm" variant="ghost" onClick={onDone}>
          Done
        </Button>
      </div>
    </div>
  );
}
