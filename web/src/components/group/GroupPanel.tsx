"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { ErrorNote, Loading, Spinner } from "@/components/ui/Feedback";
import { useGroup, useGroupActions } from "@/hooks/useGroup";
import { RANGES, type RangeDays } from "@/lib/api/group";
import { cn } from "@/lib/cn";
import { ImportBox } from "./ImportBox";
import { SummaryView } from "./SummaryView";

const dayMonth = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
});

/** The Group tab: import the class group chat, then summarize its last 1-3 days. */
export function GroupPanel({ courseId }: { courseId: string }) {
  const group = useGroup(courseId);
  const actions = useGroupActions(courseId);
  const [days, setDays] = useState<RangeDays>(1);
  const [replacing, setReplacing] = useState(false);

  if (group.isPending) return <Loading />;
  if (group.isError) return <ErrorNote error={group.error} />;
  const { chat_import: chat, summary, summaries_left_today: left } = group.data;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h2 className="text-lg font-extrabold text-ink">Group chat summary</h2>
        <p className="mt-1 text-sm text-stone-600">
          Missed the group chat? Get the deadlines, things to do and
          announcements from the last days, and add them to your planner in one
          tap. For a quiet group, pick a week or a month.
        </p>
      </div>

      {!chat || replacing ? (
        <ImportBox courseId={courseId} onDone={() => setReplacing(false)} />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl border border-stone-200 px-4 py-3 text-sm">
            <span className="text-stone-700">
              💬{" "}
              <b>
                {chat.message_count.toLocaleString()}{" "}
                {chat.message_count === 1 ? "message" : "messages"}
              </b>{" "}
              · {dayMonth.format(new Date(chat.first_at))} –{" "}
              {dayMonth.format(new Date(chat.last_at))}
            </span>
            <span className="text-xs text-stone-500">
              Deleted automatically on{" "}
              {dayMonth.format(new Date(chat.expires_at))}
            </span>
            <span className="ms-auto flex gap-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setReplacing(true)}
              >
                Import newer chat
              </Button>
              {chat.mine && (
                <Button
                  variant="ghost"
                  size="sm"
                  disabled={actions.deleteChat.isPending}
                  onClick={() =>
                    window.confirm(
                      "Delete the imported chat now? The summary stays.",
                    ) && actions.deleteChat.mutate(chat.id)
                  }
                >
                  Delete chat
                </Button>
              )}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-3">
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
                  <Spinner /> Reading the chat…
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
          {actions.deleteChat.isError && (
            <ErrorNote error={actions.deleteChat.error} />
          )}
        </div>
      )}

      {summary ? (
        <SummaryView courseId={courseId} summary={summary} />
      ) : (
        chat &&
        !replacing && (
          <p className="text-sm text-stone-500">
            Choose how many days, then press Summarize. It takes about 15
            seconds.
          </p>
        )
      )}
    </div>
  );
}
