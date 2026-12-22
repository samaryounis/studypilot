"use client";

import {
  useDeleteEvent,
  useDeleteTask,
  useEventDone,
  useTasksDone,
} from "@/hooks/usePlanner";
import type { PlannerEvent, Task } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { dueLabel, urgency, type Urgency } from "@/lib/when";
import { typeInfo } from "./kinds";
import { useCourseTones } from "./useCourseTones";

const MONTH = new Intl.DateTimeFormat("en", { month: "short" });

const WHEN_STYLE: Record<Urgency, string> = {
  overdue: "text-red-700 font-bold",
  soon: "text-brand-700 font-bold",
  later: "text-stone-500",
};

/** 🗑: the only way an item leaves the list (after a "Sure?"). */
function DeleteButton({
  title,
  busy,
  onDelete,
}: {
  title: string;
  busy: boolean;
  onDelete: () => void;
}) {
  return (
    <button
      type="button"
      disabled={busy}
      onClick={() => window.confirm(`Delete "${title}"?`) && onDelete()}
      aria-label={`Delete "${title}"`}
      title="Delete"
      className="grid size-8 shrink-0 place-items-center rounded-full text-stone-400 hover:bg-red-50 hover:text-red-700"
    >
      <svg
        viewBox="0 0 24 24"
        className="size-4"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        aria-hidden="true"
      >
        <path
          d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4h6v3"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    </button>
  );
}

export function CourseChip({ id, name }: { id: string | null; name: string | null }) {
  const tone = useCourseTones()(id);
  if (!name) return null;
  return (
    <span
      className="max-w-40 truncate rounded-full px-2 py-0.5 text-[11px] font-bold"
      style={tone ? { background: tone.bg, color: tone.fg } : undefined}
      dir="auto"
    >
      {name}
    </span>
  );
}

/** One event: its date, type, title, course and countdown. Click to edit. */
export function EventRow({
  event,
  onOpen,
}: {
  event: PlannerEvent;
  onOpen: () => void;
}) {
  const done = useEventDone();
  const remove = useDeleteEvent();
  const d = new Date(event.starts_at);
  const when = urgency(event.starts_at, event.all_day);
  const info = typeInfo(event.type);
  return (
    <li
      className={cn(
        "flex items-center gap-3 py-2.5",
        event.done && "opacity-60",
      )}
    >
      <span
        className={cn(
          "grid w-12 shrink-0 place-items-center rounded-xl py-1 leading-tight",
          event.done
            ? "bg-stone-100 text-stone-500"
            : when === "overdue"
              ? "bg-red-50 text-red-700"
              : when === "soon"
                ? "bg-brand-50 text-brand-800"
                : "bg-stone-100 text-stone-700",
        )}
      >
        <span className="text-lg font-extrabold">{d.getDate()}</span>
        <span className="text-[10px] font-bold uppercase">
          {MONTH.format(d)}
        </span>
      </span>
      <button
        type="button"
        onClick={onOpen}
        className="min-w-0 flex-1 text-start"
      >
        <span
          className={cn(
            "block truncate font-bold text-ink",
            event.done && "line-through",
          )}
          dir="auto"
        >
          <span aria-hidden>{info.icon}</span> {event.title}
        </span>
        <span className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
          <span className={event.done ? "text-stone-500" : WHEN_STYLE[when]}>
            {when === "overdue" && !event.done ? "Overdue · " : ""}
            {dueLabel(event.starts_at, event.all_day)}
          </span>
          <span className="text-stone-500">{info.label}</span>
          <CourseChip id={event.course_id} name={event.course_name} />
          {event.reminders.some((r) => !r.sent) && (
            <span title="Reminder set" aria-label="Reminder set">
              🔔
            </span>
          )}
        </span>
      </button>
      <button
        type="button"
        disabled={done.isPending}
        onClick={() => done.mutate({ id: event.id, done: !event.done })}
        aria-label={
          event.done
            ? `Mark "${event.title}" not done`
            : `Mark "${event.title}" done`
        }
        title={event.done ? "Undo" : "Done"}
        className={cn(
          "grid size-8 shrink-0 place-items-center rounded-full text-sm font-bold ring-1",
          event.done
            ? "bg-emerald-500 text-white ring-emerald-500"
            : "text-stone-400 ring-stone-200 hover:bg-emerald-50 hover:text-emerald-700",
        )}
      >
        ✓
      </button>
      <DeleteButton
        title={event.title}
        busy={remove.isPending}
        onDelete={() => remove.mutate(event.id)}
      />
    </li>
  );
}

/** One task: a tick box, its title and its due date. Click to edit.
 * With `selected` given, the box selects it instead of ticking it. */
export function TaskRow({
  task,
  onOpen,
  selected,
  onSelect,
}: {
  task: Task;
  onOpen: () => void;
  selected?: boolean;
  onSelect?: (on: boolean) => void;
}) {
  const done = useTasksDone();
  const remove = useDeleteTask();
  const when = task.due_at ? urgency(task.due_at, task.all_day) : null;
  const selecting = onSelect !== undefined;
  const checked = selecting ? Boolean(selected) : task.done;
  return (
    <li
      className={cn("flex items-start gap-3 py-2.5", task.done && "opacity-70")}
    >
      <input
        type="checkbox"
        checked={checked}
        disabled={!selecting && done.isPending}
        onChange={(e) =>
          selecting
            ? onSelect(e.target.checked)
            : done.mutate({ ids: [task.id], done: e.target.checked })
        }
        aria-label={
          selecting ? `Select "${task.title}"` : `Done: ${task.title}`
        }
        className="mt-0.5 size-5 shrink-0 accent-emerald-600"
      />
      <button
        type="button"
        onClick={onOpen}
        className="min-w-0 flex-1 text-start"
      >
        <span
          className={cn(
            "block font-semibold text-ink",
            task.done && "text-stone-500 line-through",
          )}
          dir="auto"
        >
          {task.title}
        </span>
        {(task.due_at || task.course_name) && (
          <span className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
            {task.due_at && when && (
              <span className={task.done ? "text-stone-500" : WHEN_STYLE[when]}>
                {when === "overdue" && !task.done ? "Overdue · " : "Due "}
                {dueLabel(task.due_at, task.all_day)}
              </span>
            )}
            <CourseChip id={task.course_id} name={task.course_name} />
            {task.reminders.some((r) => !r.sent) && (
              <span aria-label="Reminder set">🔔</span>
            )}
          </span>
        )}
      </button>
      {!selecting && (
        <DeleteButton
          title={task.title}
          busy={remove.isPending}
          onDelete={() => remove.mutate(task.id)}
        />
      )}
    </li>
  );
}
