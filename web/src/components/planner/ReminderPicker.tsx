"use client";

import { useAddReminder, useDeleteReminder } from "@/hooks/usePlanner";
import type { Reminder } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { ErrorNote } from "@/components/ui/Feedback";
import { reminderChoices, reminderLabel } from "./kinds";

const chip = (on: boolean) =>
  cn(
    "rounded-full px-3 py-1.5 text-xs font-bold ring-1 transition-colors",
    on
      ? "bg-brand-600 text-white ring-brand-600"
      : "bg-white text-stone-700 ring-stone-200 hover:bg-stone-50",
  );

/** For a new item: which reminders to set (minutes before). */
export function ReminderChoices({
  allDay,
  value,
  onChange,
}: {
  allDay: boolean;
  value: number[];
  onChange: (v: number[]) => void;
}) {
  return (
    <div className="flex flex-wrap gap-2">
      {reminderChoices(allDay).map((c) => {
        const on = value.includes(c.minutes);
        return (
          <button
            key={c.minutes}
            type="button"
            aria-pressed={on}
            onClick={() =>
              onChange(
                on
                  ? value.filter((m) => m !== c.minutes)
                  : [...value, c.minutes],
              )
            }
            className={chip(on)}
          >
            🔔 {c.label}
          </button>
        );
      })}
    </div>
  );
}

/** For a saved item: its reminders, each removable, and the choices not set yet. */
export function SavedReminders({
  target,
  allDay,
  reminders,
}: {
  target: { event_id: string } | { task_id: string };
  allDay: boolean;
  reminders: Reminder[];
}) {
  const add = useAddReminder();
  const remove = useDeleteReminder();
  const set = new Set(reminders.map((r) => r.before_minutes));
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-2">
        {reminders.map((r) => (
          <span
            key={r.id}
            className={cn(
              chip(true),
              "inline-flex items-center gap-1.5",
              r.sent && "opacity-60",
            )}
          >
            🔔 {reminderLabel(r.before_minutes, allDay, r.remind_at)}
            {r.sent && " (sent)"}
            <button
              type="button"
              aria-label="Remove reminder"
              disabled={remove.isPending}
              onClick={() => remove.mutate(r.id)}
              className="-me-1 rounded-full px-1 hover:bg-white/20"
            >
              ✕
            </button>
          </span>
        ))}
        {reminderChoices(allDay)
          .filter((c) => !set.has(c.minutes))
          .map((c) => (
            <button
              key={c.minutes}
              type="button"
              disabled={add.isPending}
              onClick={() =>
                add.mutate({ ...target, before_minutes: c.minutes })
              }
              className={chip(false)}
            >
              + {c.label}
            </button>
          ))}
      </div>
      <ErrorNote error={add.error} />
    </div>
  );
}
