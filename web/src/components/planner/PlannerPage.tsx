"use client";

import { useState } from "react";
import { useEvents, useTasks, useTasksDone } from "@/hooks/usePlanner";
import type { EventType, PlannerEvent, Task } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { daysUntil, urgency } from "@/lib/when";
import { Button } from "@/components/ui/Button";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { Select } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { CourseSelect } from "./CourseSelect";
import { EventForm } from "./EventForm";
import { EVENT_TYPES, fresh } from "./kinds";
import { EventRow, TaskRow } from "./Rows";
import { TaskForm } from "./TaskForm";

export type PlannerTab = "events" | "tasks";

/** All the student's events and tasks, with filters. */
export function PlannerPage({ tab: firstTab }: { tab: PlannerTab }) {
  const [tab, setTab] = useState<PlannerTab>(firstTab);
  const tabClass = (on: boolean) =>
    cn(
      "rounded-[10px] px-4 py-1.5 text-sm font-semibold",
      on ? "bg-white text-ink shadow-sm" : "text-stone-600 hover:text-ink",
    );
  return (
    <div className="mx-auto w-full max-w-3xl space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink">Planner</h1>
        <p className="text-sm text-stone-600">
          Your quizzes, deadlines and exams, and everything on your to-do list.
          Reminders show up in the 🔔 bell.
        </p>
      </div>
      <div className="inline-flex rounded-xl bg-stone-100 p-1" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "events"}
          onClick={() => setTab("events")}
          className={tabClass(tab === "events")}
        >
          Events
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "tasks"}
          onClick={() => setTab("tasks")}
          className={tabClass(tab === "tasks")}
        >
          To do
        </button>
      </div>
      {tab === "events" ? <EventsTab /> : <TasksTab />}
    </div>
  );
}

const GROUPS = ["Overdue", "Today", "This week", "Later", "Done"] as const;

function groupOf(e: PlannerEvent): (typeof GROUPS)[number] {
  if (e.done) return "Done";
  if (urgency(e.starts_at, e.all_day) === "overdue") return "Overdue";
  const days = daysUntil(e.starts_at);
  if (days === 0) return "Today";
  return days < 7 ? "This week" : "Later";
}

function EventsTab() {
  const [course, setCourse] = useState("");
  const [type, setType] = useState<EventType | "">("");
  const [showDone, setShowDone] = useState(true);
  const [editing, setEditing] = useState<PlannerEvent | "new" | null>(null);
  const events = useEvents({
    courseId: course || undefined,
    includeDone: showDone,
  });
  const list = (events.data ?? []).filter((e) => !type || e.type === type);
  const current = fresh(editing, events.data ?? []);

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="w-48">
          <CourseSelect
            value={course}
            onChange={setCourse}
            none="All courses"
          />
        </div>
        <div className="w-40">
          <Select
            value={type}
            onChange={(e) => setType(e.target.value as EventType | "")}
            aria-label="Type"
          >
            <option value="">All types</option>
            {EVENT_TYPES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </Select>
        </div>
        <label className="flex items-center gap-2 text-sm font-semibold text-stone-700">
          <input
            type="checkbox"
            checked={showDone}
            onChange={(e) => setShowDone(e.target.checked)}
            className="size-4 accent-brand-600"
          />
          Show done
        </label>
        <Button className="ms-auto" size="sm" onClick={() => setEditing("new")}>
          + Add event
        </Button>
      </div>
      {events.isPending ? (
        <Loading />
      ) : events.isError ? (
        <ErrorNote error={events.error} />
      ) : list.length === 0 ? (
        <p className="rounded-card bg-white p-6 text-sm text-stone-600">
          No events here. Press &quot;+ Add event&quot; to add a quiz, deadline
          or exam.
        </p>
      ) : (
        GROUPS.map((group) => {
          const items = list.filter((e) => groupOf(e) === group);
          if (items.length === 0) return null;
          return (
            <div key={group} className="rounded-card bg-white px-5 py-3">
              <h2
                className={cn(
                  "text-sm font-extrabold",
                  group === "Overdue" ? "text-red-700" : "text-stone-700",
                )}
              >
                {group}{" "}
                <span className="font-semibold text-stone-400">
                  ({items.length})
                </span>
              </h2>
              <ul className="divide-y divide-stone-100">
                {items.map((e) => (
                  <EventRow key={e.id} event={e} onOpen={() => setEditing(e)} />
                ))}
              </ul>
            </div>
          );
        })
      )}
      {editing && (
        <Modal
          title={editing === "new" ? "Add event" : "Edit event"}
          onClose={() => setEditing(null)}
        >
          <EventForm
            event={current === "new" ? undefined : (current ?? undefined)}
            courseId={course}
            onDone={() => setEditing(null)}
          />
        </Modal>
      )}
    </section>
  );
}

function TasksTab() {
  const [course, setCourse] = useState("");
  const [status, setStatus] = useState<"all" | "open" | "done">("all");
  const [selecting, setSelecting] = useState(false);
  const [selected, setSelected] = useState<string[]>([]);
  const [editing, setEditing] = useState<Task | "new" | null>(null);
  const tasks = useTasks(status, course || undefined);
  const done = useTasksDone();
  const list = tasks.data ?? [];
  const current = fresh(editing, list);

  const stopSelecting = () => {
    setSelecting(false);
    setSelected([]);
  };

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="w-48">
          <CourseSelect
            value={course}
            onChange={setCourse}
            none="All courses"
          />
        </div>
        <div className="w-36">
          <Select
            value={status}
            onChange={(e) => {
              setStatus(e.target.value as "all" | "open" | "done");
              stopSelecting();
            }}
            aria-label="Show"
          >
            <option value="all">All</option>
            <option value="open">Not done</option>
            <option value="done">Done</option>
          </Select>
        </div>
        {list.length > 1 &&
          (selecting ? (
            <>
              <Button
                size="sm"
                disabled={selected.length === 0 || done.isPending}
                onClick={() =>
                  done.mutate(
                    { ids: selected, done: status !== "done" },
                    { onSuccess: stopSelecting },
                  )
                }
              >
                {status !== "done" ? "Mark" : "Reopen"} {selected.length || ""}{" "}
                {status !== "done" ? "done" : ""}
              </Button>
              <Button size="sm" variant="ghost" onClick={stopSelecting}>
                Cancel
              </Button>
            </>
          ) : (
            <Button
              size="sm"
              variant="secondary"
              onClick={() => setSelecting(true)}
            >
              Select
            </Button>
          ))}
        <Button className="ms-auto" size="sm" onClick={() => setEditing("new")}>
          + Add task
        </Button>
      </div>
      {tasks.isPending ? (
        <Loading />
      ) : tasks.isError ? (
        <ErrorNote error={tasks.error} />
      ) : list.length === 0 ? (
        <p className="rounded-card bg-white p-6 text-sm text-stone-600">
          {status === "done"
            ? "Nothing done yet."
            : status === "open"
              ? "Nothing to do. Nice!"
              : 'No tasks yet. Press "+ Add task".'}
        </p>
      ) : (
        <ul className="divide-y divide-stone-100 rounded-card bg-white px-5 py-2">
          {list.map((t) => (
            <TaskRow
              key={t.id}
              task={t}
              onOpen={() => setEditing(t)}
              selected={selected.includes(t.id)}
              onSelect={
                selecting
                  ? (on) =>
                      setSelected((s) =>
                        on ? [...s, t.id] : s.filter((id) => id !== t.id),
                      )
                  : undefined
              }
            />
          ))}
        </ul>
      )}
      <ErrorNote error={done.error} />
      {editing && (
        <Modal
          title={editing === "new" ? "Add task" : "Edit task"}
          onClose={() => setEditing(null)}
        >
          <TaskForm
            task={current === "new" ? undefined : (current ?? undefined)}
            courseId={course}
            onDone={() => setEditing(null)}
          />
        </Modal>
      )}
    </section>
  );
}
