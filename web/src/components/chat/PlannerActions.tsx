"use client";

import Link from "next/link";
import { useState } from "react";
import type { ChatAction } from "@/lib/api/types";
import { useDeleteEvent, useDeleteTask } from "@/hooks/usePlanner";

/**
 * Under a chat reply that added things to the planner: each one with Undo
 * (deletes it), and a link to the Planner to change times or titles.
 */
export function PlannerActions({ actions }: { actions: ChatAction[] }) {
  const [undone, setUndone] = useState<string[]>([]);
  const deleteTask = useDeleteTask();
  const deleteEvent = useDeleteEvent();
  if (actions.length === 0) {
    return (
      <Link
        href="/planner"
        className="mt-2 inline-block text-xs font-semibold text-brand-700 hover:underline"
      >
        Open planner →
      </Link>
    );
  }

  function undo(action: ChatAction) {
    const remove = action.kind === "task" ? deleteTask : deleteEvent;
    remove.mutate(action.id, {
      onSuccess: () => setUndone((ids) => [...ids, action.id]),
      // Already deleted in the Planner: nothing left to undo.
      onError: () => setUndone((ids) => [...ids, action.id]),
    });
  }
  const busy = deleteTask.isPending || deleteEvent.isPending;

  return (
    <div className="mt-3 space-y-1.5 border-t border-stone-200 pt-3">
      {actions.map((a) => (
        <div key={a.id} className="flex items-center gap-2 text-xs">
          <span className="min-w-0 flex-1 truncate text-stone-600" dir="auto">
            {undone.includes(a.id) ? <s>{a.title}</s> : a.title}
          </span>
          {undone.includes(a.id) ? (
            <span className="text-stone-500">Removed</span>
          ) : (
            <button
              type="button"
              disabled={busy}
              onClick={() => undo(a)}
              className="rounded-full border border-stone-300 px-2.5 py-1 font-semibold text-stone-700 hover:bg-white disabled:opacity-50"
            >
              Undo
            </button>
          )}
        </div>
      ))}
      <Link
        href="/planner"
        className="inline-block pt-1 text-xs font-semibold text-brand-700 hover:underline"
      >
        Open planner →
      </Link>
    </div>
  );
}
