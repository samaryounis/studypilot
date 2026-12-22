"use client";

import Link from "next/link";
import type { ChatSummary, SummaryItem } from "@/lib/api/types";
import { Badge } from "@/components/ui/Badge";
import { useGroupActions } from "@/hooks/useGroup";
import { RANGES } from "@/lib/api/group";
import { dueLabel, urgency } from "@/lib/when";
import { CourseChip } from "@/components/planner/Rows";
import { cn } from "@/lib/cn";

const ICONS: Record<string, string> = {
  quiz: "📝",
  assignment: "📄",
  project: "🛠️",
  exam: "🎓",
  deadline: "⏰",
  other: "📌",
};
const dayMonth = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
});

/** The summary: a few sentences, then deadlines, things to do and news. */
export function SummaryView({ summary }: { summary: ChatSummary }) {
  const sections: {
    kind: SummaryItem["kind"];
    title: string;
    empty: string;
  }[] = [
    {
      kind: "deadline",
      title: "Deadlines",
      empty: "No quizzes, exams or deadlines mentioned.",
    },
    { kind: "action", title: "To do", empty: "Nothing you were asked to do." },
    {
      kind: "announcement",
      title: "Announcements",
      empty: "No announcements.",
    },
  ];
  const from = dayMonth.format(new Date(summary.range_from));
  const to = dayMonth.format(new Date(summary.range_to));
  const heading =
    RANGES.find((r) => r.days === summary.days)?.heading ??
    `Last ${summary.days} days`;

  return (
    <div className="space-y-5">
      <div className="rounded-2xl bg-stone-50 p-5">
        <p className="text-xs font-semibold uppercase tracking-wide text-stone-500">
          {heading} of{" "}
          {summary.chat_count > 1 ? `${summary.chat_count} chats` : "the chat"}{" "}
          · {from === to ? from : `${from} – ${to}`} ·{" "}
          {summary.message_count === 1
            ? "1 message"
            : `${summary.message_count} messages`}
        </p>
        <p
          dir="auto"
          className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-ink"
        >
          {summary.short_summary}
        </p>
      </div>

      {sections.map((s) => {
        const items = summary.items.filter((i) => i.kind === s.kind);
        // Dismissed ones go last, greyed, with Undo.
        const ordered = [
          ...items.filter((i) => i.state !== "dismissed"),
          ...items.filter((i) => i.state === "dismissed"),
        ];
        return (
          <section key={s.kind} aria-label={s.title}>
            <h3 className="mb-2 text-sm font-extrabold text-ink">
              {s.title}{" "}
              {items.length > 0 && (
                <span className="text-stone-400">({items.length})</span>
              )}
            </h3>
            {ordered.length === 0 ? (
              <p className="text-sm text-stone-500">{s.empty}</p>
            ) : (
              <ul className="space-y-2">
                {ordered.map((item) => (
                  <ItemCard key={item.id} item={item} />
                ))}
              </ul>
            )}
          </section>
        );
      })}
    </div>
  );
}

function ItemCard({ item }: { item: SummaryItem }) {
  const { accept, dismiss, restore } = useGroupActions();
  const busy = accept.isPending || dismiss.isPending || restore.isPending;
  const dismissed = item.state === "dismissed";
  // A quiz or deadline that already happened: nothing to add any more.
  const passed =
    !!item.due_at && urgency(item.due_at, !!item.all_day) === "overdue";
  const accepted = item.state === "accepted";
  const icon =
    item.kind === "deadline"
      ? (ICONS[item.event_type ?? "other"] ?? "📌")
      : item.kind === "action"
        ? "✅"
        : "📣";
  const addLabel =
    item.kind === "deadline" && item.due_at ? "Add to planner" : "Add as task";

  return (
    <li
      className={cn(
        "flex items-start gap-3 rounded-xl border border-stone-200 bg-white p-3.5",
        dismissed && "opacity-50",
      )}
    >
      <span className="mt-0.5 text-lg" aria-hidden="true">
        {icon}
      </span>
      <div className="min-w-0 flex-1">
        <p
          dir="auto"
          className={cn(
            "text-sm font-semibold text-ink",
            dismissed && "line-through",
          )}
        >
          {item.text}
        </p>
        <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-stone-600">
          <CourseChip id={item.course_id} name={item.course_name} />
          {passed && <Badge tone="neutral">Passed</Badge>}
          {item.kind !== "announcement" &&
            (item.due_at ? (
              <span
                className={cn(
                  "font-semibold",
                  passed ? "text-stone-500" : "text-brand-700",
                )}
              >
                {dueLabel(item.due_at, !!item.all_day)}
              </span>
            ) : (
              item.kind === "deadline" && <span>No date given</span>
            ))}
          {item.assignee && item.assignee !== "everyone" && (
            <span>· for {item.assignee}</span>
          )}
          {item.author && <span dir="auto">— {item.author}</span>}
          {item.kind === "deadline" &&
            !passed &&
            item.confidence !== "high" && (
              <Badge tone="partial">
                {item.confidence === "low"
                  ? "Not sure: check the date"
                  : "Check the date"}
              </Badge>
            )}
        </div>
        {item.evidence && item.kind === "deadline" && (
          <p
            dir="auto"
            className="mt-1.5 border-s-2 border-stone-200 ps-2 text-xs italic text-stone-500"
          >
            “{item.evidence}”
          </p>
        )}
      </div>

      <div className="flex shrink-0 flex-col items-end gap-1.5 sm:flex-row sm:items-center">
        {accepted ? (
          <Link
            href="/planner"
            className="text-xs font-semibold text-emerald-700 hover:underline"
          >
            ✓ In your planner
          </Link>
        ) : dismissed ? (
          <button
            type="button"
            disabled={busy}
            onClick={() => restore.mutate(item.id)}
            className="text-xs font-semibold text-stone-600 hover:underline"
          >
            Undo
          </button>
        ) : (
          <>
            {item.kind !== "announcement" && !passed && (
              <button
                type="button"
                disabled={busy}
                onClick={() => accept.mutate(item.id)}
                className="rounded-full bg-brand-500 px-3 py-1.5 text-xs font-bold text-white hover:bg-brand-600 disabled:opacity-50"
              >
                {addLabel}
              </button>
            )}
            <button
              type="button"
              disabled={busy}
              onClick={() => dismiss.mutate(item.id)}
              className="rounded-full border border-stone-300 px-3 py-1.5 text-xs font-semibold text-stone-600 hover:bg-stone-50 disabled:opacity-50"
            >
              Dismiss
            </button>
          </>
        )}
      </div>
    </li>
  );
}
