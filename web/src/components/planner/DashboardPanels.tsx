"use client";

import Link from "next/link";
import { useState } from "react";
import { useCreateTask, useEvents, useTasks } from "@/hooks/usePlanner";
import type { PlannerEvent, Task } from "@/lib/api/types";
import { Input } from "@/components/ui/Field";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { Modal } from "@/components/ui/Modal";
import { EventForm } from "./EventForm";
import { fresh } from "./kinds";
import { EventRow, TaskRow } from "./Rows";
import { TaskForm } from "./TaskForm";

const SHOWN = 6;
const WEEK_MS = 7 * 86_400_000;

function PanelHead({
  title,
  onAdd,
  addLabel,
}: {
  title: string;
  onAdd: () => void;
  addLabel: string;
}) {
  return (
    <div className="flex items-center justify-between gap-2">
      <h2 className="text-lg font-extrabold tracking-[-0.01em] text-ink">
        {title}
      </h2>
      <button
        type="button"
        onClick={onAdd}
        className="rounded-full bg-brand-50 px-3 py-1.5 text-xs font-bold text-brand-800 hover:bg-brand-100"
      >
        + {addLabel}
      </button>
    </div>
  );
}

function SeeAll({ more, tab }: { more: number; tab: "events" | "tasks" }) {
  return (
    <Link
      href={`/planner?tab=${tab}`}
      className="mt-2 inline-block text-sm font-bold text-brand-700 hover:underline"
    >
      {more > 0 ? `See all (${more} more) →` : "Open planner →"}
    </Link>
  );
}

/** What's coming up: events not done yet, overdue ones (last 7 days) first. */
export function UpcomingPanel() {
  // Fixed for this visit, so the list isn't asked for again on every render.
  const [from] = useState(() => new Date(Date.now() - WEEK_MS).toISOString());
  const events = useEvents({ from });
  const [editing, setEditing] = useState<PlannerEvent | "new" | null>(null);
  const list = events.data ?? [];
  const current = fresh(editing, list);

  return (
    <section className="rounded-card bg-white p-5">
      <PanelHead
        title="Coming up"
        addLabel="Add event"
        onAdd={() => setEditing("new")}
      />
      {events.isPending ? (
        <Loading />
      ) : events.isError ? (
        <ErrorNote error={events.error} />
      ) : list.length === 0 ? (
        <p className="mt-3 text-sm text-stone-600">
          Nothing yet. Add your quizzes, deadlines and exams, and set a reminder
          so they never sneak up on you.
        </p>
      ) : (
        <ul className="mt-2 divide-y divide-stone-100">
          {list.slice(0, SHOWN).map((e) => (
            <EventRow key={e.id} event={e} onOpen={() => setEditing(e)} />
          ))}
        </ul>
      )}
      <SeeAll more={list.length - SHOWN} tab="events" />
      {editing && (
        <Modal
          title={editing === "new" ? "Add event" : "Edit event"}
          onClose={() => setEditing(null)}
        >
          <EventForm
            event={current === "new" ? undefined : (current ?? undefined)}
            onDone={() => setEditing(null)}
          />
        </Modal>
      )}
    </section>
  );
}

/** Open tasks, with a quick "add" box. */
export function TodoPanel() {
  const tasks = useTasks("open");
  const create = useCreateTask();
  const [title, setTitle] = useState("");
  const [editing, setEditing] = useState<Task | "new" | null>(null);
  const list = tasks.data ?? [];
  const current = fresh(editing, list);

  return (
    <section className="rounded-card bg-white p-5">
      <PanelHead
        title="To do"
        addLabel="Add task"
        onAdd={() => setEditing("new")}
      />
      <form
        className="mt-3"
        onSubmit={(e) => {
          e.preventDefault();
          if (title.trim())
            create.mutate(
              { title, all_day: false, reminders: [] },
              { onSuccess: () => setTitle("") },
            );
        }}
      >
        <Input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Quick add: type a task and press Enter"
          aria-label="New task"
          maxLength={200}
          dir="auto"
          disabled={create.isPending}
        />
      </form>
      <ErrorNote error={create.error} />
      {tasks.isPending ? (
        <Loading />
      ) : tasks.isError ? (
        <ErrorNote error={tasks.error} />
      ) : list.length === 0 ? (
        <p className="mt-3 text-sm text-stone-600">
          All clear. Nothing left to do.
        </p>
      ) : (
        <ul className="mt-1 divide-y divide-stone-100">
          {list.slice(0, SHOWN).map((t) => (
            <TaskRow key={t.id} task={t} onOpen={() => setEditing(t)} />
          ))}
        </ul>
      )}
      <SeeAll more={list.length - SHOWN} tab="tasks" />
      {editing && (
        <Modal
          title={editing === "new" ? "Add task" : "Edit task"}
          onClose={() => setEditing(null)}
        >
          <TaskForm
            task={current === "new" ? undefined : (current ?? undefined)}
            onDone={() => setEditing(null)}
          />
        </Modal>
      )}
    </section>
  );
}
