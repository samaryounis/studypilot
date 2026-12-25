import { apiFetch, json } from "./client";
import type { ActivityDay, Heartbeat, StatsOverview, WeakTopic } from "./types";

export type StatsRange = { from: string; to: string; courseId: string | null };

function query(r: Partial<StatsRange>): string {
  const q = new URLSearchParams();
  if (r.from) q.set("from", r.from);
  if (r.to) q.set("to", r.to);
  if (r.courseId) q.set("course_id", r.courseId);
  return q.toString();
}

/**
 * Seconds of active study on a page. `keepalive` lets the last one of a page
 * still arrive while the tab closes.
 */
export const sendHeartbeat = (body: Heartbeat, keepalive = false) =>
  apiFetch<void>("/stats/heartbeat", {
    method: "POST",
    body: json(body),
    keepalive,
  });

/** One entry per day of the range, oldest first. */
export const getActivity = (r: StatsRange) =>
  apiFetch<ActivityDay[]>(`/stats/activity?${query(r)}`);

export const getOverview = (r: StatsRange) =>
  apiFetch<StatsOverview>(`/stats/overview?${query(r)}`);

export const getWeakTopics = (courseId: string | null) =>
  apiFetch<WeakTopic[]>(`/stats/weak-topics?${query({ courseId })}`);
