"use client";

import { useState } from "react";
import {
  useCreateTask,
  useDeleteTask,
  useUpdateTask,
} from "@/hooks/usePlanner";
import type { Task } from "@/lib/api/types";
import { fromIso, toIso } from "@/lib/when";
import { Button } from "@/components/ui/Button";
import { ErrorNote } from "@/components/ui/Feedback";
import { Input, Label, Textarea } from "@/components/ui/Field";
import { CourseSelect } from "./CourseSelect";
import { ReminderChoices, SavedReminders } from "./ReminderPicker";

/** Add a task, or change or delete one. The due date is optional. */
export function TaskForm({
  task,
  courseId = "",
  title: firstTitle = "",
  onDone,
}: {
  task?: Task;
  courseId?: string;
  title?: string;
  onDone: () => void;
}) {
  const due = task?.due_at ? fromIso(task.due_at, task.all_day) : null;
  const [title, setTitle] = useState(task?.title ?? firstTitle);
  const [date, setDate] = useState(due?.date ?? "");
  const [clock, setClock] = useState(due?.clock ?? "");
  const [course, setCourse] = useState(task?.course_id ?? courseId);
  const [notes, setNotes] = useState(task?.notes ?? "");
  const [reminders, setReminders] = useState<number[]>([]);
  const create = useCreateTask();
  const update = useUpdateTask();
  const remove = useDeleteTask();
  const busy = create.isPending || update.isPending || remove.isPending;
  const allDay = !clock;

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const fields = {
      title,
      due_at: date ? toIso(date, clock) : null,
      all_day: allDay,
      course_id: course || null,
      notes: notes.trim() || null,
    };
    if (task)
      update.mutate({ id: task.id, body: fields }, { onSuccess: onDone });
    else
      create.mutate(
        {
          ...fields,
          reminders: date ? reminders.map((m) => ({ before_minutes: m })) : [],
        },
        { onSuccess: onDone },
      );
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <label className="block">
        <Label>To do</Label>
        <Input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="e.g. Solve sheet 3"
          maxLength={200}
          required
          dir="auto"
          autoFocus
        />
      </label>
      <div className="grid grid-cols-2 gap-3">
        <label className="block">
          <Label>Due date (optional)</Label>
          <Input
            type="date"
            value={date}
            onChange={(e) => setDate(e.target.value)}
          />
        </label>
        <label className="block">
          <Label>Time (optional)</Label>
          <Input
            type="time"
            value={clock}
            disabled={!date}
            onChange={(e) => {
              setClock(e.target.value);
              setReminders([]);
            }}
          />
        </label>
      </div>
      <label className="block">
        <Label>Course</Label>
        <CourseSelect value={course} onChange={setCourse} />
      </label>
      <label className="block">
        <Label>Notes</Label>
        <Textarea
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          rows={2}
          maxLength={2000}
          dir="auto"
        />
      </label>
      {(task?.due_at || (!task && date)) && (
        <div>
          <Label>Remind me</Label>
          {task ? (
            <SavedReminders
              target={{ task_id: task.id }}
              allDay={task.all_day}
              reminders={task.reminders}
            />
          ) : (
            <ReminderChoices
              allDay={allDay}
              value={reminders}
              onChange={setReminders}
            />
          )}
        </div>
      )}
      <ErrorNote error={create.error ?? update.error ?? remove.error} />
      <div className="flex items-center gap-2 pt-1">
        <Button type="submit" disabled={busy || !title.trim()}>
          {task ? "Save" : "Add task"}
        </Button>
        {task && (
          <Button
            type="button"
            variant="ghost"
            disabled={busy}
            className="ms-auto text-red-700 hover:bg-red-50 hover:text-red-800"
            onClick={() =>
              window.confirm(`Delete "${task.title}"?`) &&
              remove.mutate(task.id, { onSuccess: onDone })
            }
          >
            Delete
          </Button>
        )}
      </div>
    </form>
  );
}
