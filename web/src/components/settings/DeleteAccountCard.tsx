"use client";

import { useState } from "react";
import { useDeleteAccount } from "@/hooks/useSettings";
import type { Me } from "@/lib/api/types";
import { DELETE_WORD } from "@/lib/settings";
import { Button } from "@/components/ui/Button";
import { Card, CardTitle } from "@/components/ui/Card";
import { ErrorNote } from "@/components/ui/Feedback";
import { Input, Label } from "@/components/ui/Field";

/** Deleting the account: what goes, what stays, and a typed yes. */
export function DeleteAccountCard({ me }: { me: Me }) {
  const remove = useDeleteAccount();
  const [typed, setTyped] = useState("");
  const confirmed = typed.trim().toUpperCase() === DELETE_WORD;

  return (
    <Card className="ring-2 ring-rose-100">
      <CardTitle>Delete your account</CardTitle>
      {me.is_admin ? (
        <p className="mt-2 text-sm text-stone-600">
          You’re the site admin, so this account can’t be deleted here. It’s set
          on the server (ADMIN_EMAILS).
        </p>
      ) : (
        <>
          <ul className="mt-2 list-disc space-y-1 ps-5 text-sm text-stone-600">
            <li>
              <strong className="text-ink">Deleted:</strong> your answers,
              quizzes, mock exams, flashcards and reviews, tutor chats, study
              plans, events, tasks, notes on slides and progress, the courses
              only you are in (with their files), and your sign-in.
            </li>
            <li>
              <strong className="text-ink">Kept:</strong> courses you share with
              others, and the files in them.
            </li>
            <li>
              This can’t be undone. To keep a copy, download your data first.
            </li>
          </ul>
          <form
            className="mt-4 space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              if (confirmed) remove.mutate();
            }}
          >
            <label className="block max-w-xs">
              <Label>Type {DELETE_WORD} to confirm</Label>
              <Input
                value={typed}
                onChange={(e) => setTyped(e.target.value)}
                autoComplete="off"
                spellCheck={false}
              />
            </label>
            {remove.isError && <ErrorNote error={remove.error} />}
            <Button
              type="submit"
              disabled={!confirmed || remove.isPending}
              className="bg-rose-700 hover:bg-rose-800 disabled:bg-rose-700/40"
            >
              {remove.isPending ? "Deleting…" : "Delete my account"}
            </Button>
          </form>
        </>
      )}
    </Card>
  );
}
