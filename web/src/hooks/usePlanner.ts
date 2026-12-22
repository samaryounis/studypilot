import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  addReminder,
  createEvent,
  createTask,
  deleteEvent,
  deleteReminder,
  deleteTask,
  listEvents,
  listNotifications,
  listTasks,
  notificationCount,
  readAllNotifications,
  readNotification,
  setEventDone,
  setTasksDone,
  updateEvent,
  updateTask,
  type EventFilter,
  type TaskStatus,
} from "@/lib/api/planner";
import type { EventUpdate, TaskUpdate } from "@/lib/api/types";
import { keys } from "@/lib/queryKeys";

export function useEvents(filter: EventFilter = {}) {
  return useQuery({
    queryKey: keys.events(filter),
    queryFn: () => listEvents(filter),
  });
}

export function useTasks(status: TaskStatus = "open", courseId?: string) {
  return useQuery({
    queryKey: keys.tasks(status, courseId),
    queryFn: () => listTasks(status, courseId),
  });
}

/** Every planner change refreshes every planner list: they are small. */
function usePlannerMutation<A, R>(fn: (a: A) => Promise<R>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () =>
      void queryClient.invalidateQueries({ queryKey: ["planner"] }),
  });
}

export const useCreateEvent = () => usePlannerMutation(createEvent);
export const useUpdateEvent = () =>
  usePlannerMutation((a: { id: string; body: EventUpdate }) =>
    updateEvent(a.id, a.body),
  );
export const useEventDone = () =>
  usePlannerMutation((a: { id: string; done: boolean }) =>
    setEventDone(a.id, a.done),
  );
export const useDeleteEvent = () => usePlannerMutation(deleteEvent);

export const useCreateTask = () => usePlannerMutation(createTask);
export const useUpdateTask = () =>
  usePlannerMutation((a: { id: string; body: TaskUpdate }) =>
    updateTask(a.id, a.body),
  );
export const useTasksDone = () =>
  usePlannerMutation((a: { ids: string[]; done: boolean }) =>
    setTasksDone(a.ids, a.done),
  );
export const useDeleteTask = () => usePlannerMutation(deleteTask);

export const useAddReminder = () => usePlannerMutation(addReminder);
export const useDeleteReminder = () => usePlannerMutation(deleteReminder);

const BELL_POLL_MS = 60_000;

/** Unread count for the bell; asks again every minute (reminders arrive on
 * their own) and whenever the tab comes back into view. */
export function useNotificationCount() {
  return useQuery({
    queryKey: keys.notificationCount(),
    queryFn: notificationCount,
    refetchInterval: BELL_POLL_MS,
  });
}

export function useNotifications(enabled: boolean) {
  return useQuery({
    queryKey: keys.notifications(),
    queryFn: listNotifications,
    enabled,
  });
}

function useBellMutation<A = void>(fn: (a: A) => Promise<void>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () =>
      void queryClient.invalidateQueries({ queryKey: keys.notifications() }),
  });
}

export const useReadNotification = () => useBellMutation(readNotification);
export const useReadAllNotifications = () => useBellMutation(readAllNotifications);
