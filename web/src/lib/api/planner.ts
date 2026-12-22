import { apiFetch } from "./client";
import type {
  AppNotification,
  EventIn,
  EventUpdate,
  PlannerEvent,
  Reminder,
  ReminderIn,
  Task,
  TaskIn,
  TaskUpdate,
} from "./types";

const json = (method: string, body: unknown): RequestInit => ({
  method,
  body: JSON.stringify(body),
});

export type EventFilter = {
  from?: string;
  to?: string;
  courseId?: string;
  includeDone?: boolean;
};

export function listEvents(f: EventFilter = {}) {
  const q = new URLSearchParams();
  if (f.from) q.set("from", f.from);
  if (f.to) q.set("to", f.to);
  if (f.courseId) q.set("course_id", f.courseId);
  if (f.includeDone) q.set("include_done", "true");
  return apiFetch<PlannerEvent[]>(`/events?${q}`);
}
export const createEvent = (body: EventIn) =>
  apiFetch<PlannerEvent>("/events", json("POST", body));
export const updateEvent = (id: string, body: EventUpdate) =>
  apiFetch<PlannerEvent>(`/events/${id}`, json("PATCH", body));
export const setEventDone = (id: string, done: boolean) =>
  apiFetch<PlannerEvent>(`/events/${id}/done`, json("POST", { done }));
export const deleteEvent = (id: string) =>
  apiFetch<void>(`/events/${id}`, { method: "DELETE" });

export type TaskStatus = "open" | "done" | "all";
export const listTasks = (status: TaskStatus = "open", courseId?: string) =>
  apiFetch<Task[]>(
    `/tasks?status=${status}${courseId ? `&course_id=${courseId}` : ""}`,
  );
export const createTask = (body: TaskIn) =>
  apiFetch<Task>("/tasks", json("POST", body));
export const updateTask = (id: string, body: TaskUpdate) =>
  apiFetch<Task>(`/tasks/${id}`, json("PATCH", body));
export const setTasksDone = (ids: string[], done: boolean) =>
  apiFetch<{ changed: number }>("/tasks/done", json("POST", { ids, done }));
export const deleteTask = (id: string) =>
  apiFetch<void>(`/tasks/${id}`, { method: "DELETE" });

export const addReminder = (body: ReminderIn) =>
  apiFetch<Reminder>("/reminders", json("POST", body));
export const deleteReminder = (id: string) =>
  apiFetch<void>(`/reminders/${id}`, { method: "DELETE" });

export const listNotifications = () =>
  apiFetch<AppNotification[]>("/notifications");
export const notificationCount = () =>
  apiFetch<{ unread: number }>("/notifications/count");
export const readNotification = (id: string) =>
  apiFetch<void>(`/notifications/${id}/read`, { method: "POST" });
export const readAllNotifications = () =>
  apiFetch<void>("/notifications/read-all", { method: "POST" });
