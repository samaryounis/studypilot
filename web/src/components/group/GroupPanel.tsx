"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { ErrorNote, Loading, Spinner } from "@/components/ui/Feedback";
import { useGroup, useGroupActions } from "@/hooks/useGroup";
import { RANGES, type RangeDays } from "@/lib/api/group";
import type { ChatImport } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { ChatList } from "./ChatList";
import { ImportBox } from "./ImportBox";
import { SummaryView } from "./SummaryView";

/** The Group page: the student's class group chats (WhatsApp, Telegram or
 * both, usually about every course), and one summary of their last days. */
export function GroupPanel() {
  const group = useGroup();
  const actions = useGroupActions();
  const [days, setDays] = useState<RangeDays>(1);
  const [adding, setAdding] = useState(false);
  const [added, setAdded] = useState<ChatImport | null>(null);

  if (group.isPending) return <Loading />;
  if (group.isError) return <ErrorNote error={group.error} />;
  const {
    chats,
    max_chats: max,
    summary,
    summaries_left_today: left,
  } = group.data;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink">
          Group chats
        </h1>
        <p className="mt-1 text-sm text-stone-600">
          Your class groups talk about every course. Import them from WhatsApp
          and Telegram, and one summary reads them all: deadlines, things to do
          and announcements, each with its course, ready to add to your planner.
          Only you can see your chats and summaries.
        </p>
      </div>

      {chats.length === 0 ? (
        <ImportBox onDone={setAdded} />
      ) : (
        <div className="space-y-4">
          <ChatList chats={chats} />
          {added && !adding && (
            <p role="status" className="text-sm text-emerald-800" dir="auto">
              {added.replaced
                ? `Updated “${added.name}” with the newer export.`
                : `Added “${added.name}”.`}
            </p>
          )}
          {adding ? (
            <ImportBox
              more
              onDone={(chat) => {
                setAdded(chat);
                setAdding(false);
              }}
              onCancel={() => setAdding(false)}
            />
          ) : (
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  setAdded(null);
                  setAdding(true);
                }}
              >
                + Add or update a chat
              </Button>
              {chats.length >= max && (
                <span className="text-xs text-stone-500">
                  {max} chats is the most. A newer export of one of them still
                  works; to add another group, delete one first.
                </span>
              )}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-3 border-t border-stone-100 pt-4">
            <div
              role="radiogroup"
              aria-label="Days to summarize"
              className="flex flex-wrap rounded-2xl bg-stone-100 p-1 sm:rounded-full"
            >
              {RANGES.map(({ days: n, label }) => (
                <button
                  key={n}
                  type="button"
                  role="radio"
                  aria-checked={days === n}
                  onClick={() => setDays(n)}
                  className={cn(
                    "rounded-full px-3.5 py-1.5 text-xs font-bold transition-colors",
                    days === n
                      ? "bg-white text-ink shadow-sm"
                      : "text-stone-500 hover:text-ink",
                  )}
                >
                  {label}
                </button>
              ))}
            </div>
            <Button
              onClick={() => actions.summarize.mutate(days)}
              disabled={actions.summarize.isPending || left === 0}
            >
              {actions.summarize.isPending ? (
                <span className="flex items-center gap-2">
                  <Spinner />{" "}
                  {chats.length > 1
                    ? "Reading the chats…"
                    : "Reading the chat…"}
                </span>
              ) : summary ? (
                "Summarize again"
              ) : (
                "Summarize"
              )}
            </Button>
            {left !== null && left <= 3 && (
              <span className="text-xs text-stone-500" aria-live="polite">
                {left === 0
                  ? "You've made today's summaries. You can make more after midnight."
                  : `${left} summaries left today`}
              </span>
            )}
          </div>
          {actions.summarize.isError && (
            <ErrorNote error={actions.summarize.error} />
          )}
        </div>
      )}

      {summary ? (
        <SummaryView summary={summary} />
      ) : (
        chats.length > 0 && (
          <p className="text-sm text-stone-500">
            Choose how many days, then press Summarize. It reads all your chats
            and takes about 15 seconds.
          </p>
        )
      )}
    </div>
  );
}
