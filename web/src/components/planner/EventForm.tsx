"use client";

import { useState } from "react";
import {
  useCreateEvent,
  useDeleteEvent,
  useUpdateEvent,
} from "@/hooks/usePlanner";
import type { EventType, PlannerEvent } from "@/lib/api/types";
import { fromIso, toIso, todayInput } from "@/lib/when";
import { Button } from "@/components/ui/Button";
import { ErrorNote } from "@/components/ui/Feedback";
import { Input, Label, Textarea } from "@/components/ui/Field";
import { CourseSelect } from "./CourseSelect";
import { EVENT_TYPES } from "./kinds";
import { ReminderChoices, SavedReminders } from "./ReminderPicker";

/** Add an event, or change or delete one. */
export function EventForm({
  event,
  courseId = "",
  onDone,
}: {
  event?: PlannerEvent;
  courseId?: string;
  onDone: () => void;
}) {
  const start = event ? fromIso(event.starts_at, event.all_day) : null;
  const [title, setTitle] = useState(event?.title ?? "");
  const [type, setType] = useState<EventType>(event?.type ?? "quiz");
  const [date, setDate] = useState(start?.date ?? todayInput());
  const [allDay, setAllDay] = useState(event?.all_day ?? false);
  const [clock, setClock] = useState(start?.clock || "09:00");
  const [course, setCourse] = useState(event?.course_id ?? courseId);
  const [notes, setNotes] = useState(event?.notes ?? "");
  const [reminders, setReminders] = useState<number[]>([]);
  const create = useCreateEvent();
  const update = useUpdateEvent();
  const remove = useDeleteEvent();
  const busy = create.isPending || update.isPending || remove.isPending;

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const fields = {
      title,
      type,
      starts_at: toIso(date, allDay ? "" : clock),
      all_day: allDay,
      course_id: course || null,
      notes: notes.trim() || null,
    };
    if (event)
      update.mutate({ id: event.id, body: fields }, { onSuccess: onDone });
    else
      create.mutate(
        { ...fields, reminders: reminders.map((m) => ({ before_minutes: m })) },
        { onSuccess: onDone },
      );
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <label className="block">
        <Label>What is it?</Label>
        <Input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="e.g. Quiz 2 on chapters 3–4"
          maxLength={200}
          required
          dir="auto"
          autoFocus
        />
      </label>
      <div>
        <Label>Type</Label>
        <div className="flex flex-wrap gap-2">
          {EVENT_TYPES.map((t) => (
            <button
              key={t.value}
              type="button"
              aria-pressed={type === t.value}
              onClick={() => setType(t.value)}
              className={
                type === t.value
                  ? "rounded-full bg-ink px-3 py-1.5 text-xs font-bold text-white"
                  : "rounded-full bg-stone-100 px-3 py-1.5 text-xs font-bold text-stone-700 hover:bg-stone-200"
              }
            >
              {t.icon} {t.label}
            </button>
          ))}
        </div>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <label className="block">
          <Label>Date</Label>
          <Input
            type="date"
            value={date}
            onChange={(e) => setDate(e.target.value)}
            required
          />
        </label>
        <label className="block">
          <Label>Time</Label>
          <Input
            type="time"
            value={clock}
            onChange={(e) => setClock(e.target.value)}
            disabled={allDay}
            required={!allDay}
          />
        </label>
      </div>
      <label className="flex items-center gap-2 text-sm font-semibold text-stone-700">
        <input
          type="checkbox"
          checked={allDay}
          onChange={(e) => {
            setAllDay(e.target.checked);
            setReminders([]); // the choices differ for all-day items
          }}
          className="size-4 accent-brand-600"
        />
        All day (no set time)
      </label>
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
          placeholder="Room, what it covers, what to bring…"
          dir="auto"
        />
      </label>
      <div>
        <Label>Remind me</Label>
        {event ? (
          <SavedReminders
            target={{ event_id: event.id }}
            allDay={event.all_day}
            reminders={event.reminders}
          />
        ) : (
          <ReminderChoices
            allDay={allDay}
            value={reminders}
            onChange={setReminders}
          />
        )}
      </div>
      <ErrorNote error={create.error ?? update.error ?? remove.error} />
      <div className="flex items-center gap-2 pt-1">
        <Button type="submit" disabled={busy || !title.trim()}>
          {event ? "Save" : "Add event"}
        </Button>
        {event && (
          <Button
            type="button"
            variant="ghost"
            disabled={busy}
            className="ms-auto text-red-700 hover:bg-red-50 hover:text-red-800"
            onClick={() =>
              window.confirm(`Delete "${event.title}"?`) &&
              remove.mutate(event.id, { onSuccess: onDone })
            }
          >
            Delete
          </Button>
        )}
      </div>
    </form>
  );
}
