import { apiFetch, json } from "./client";
import type { Roadmap } from "./types";

export const getRoadmap = (courseId: string) =>
  apiFetch<Roadmap>(`/courses/${courseId}/roadmap`);

export const completeTopic = (topicId: string, completed: boolean) =>
  apiFetch<void>(`/topics/${topicId}/complete`, {
    method: "POST",
    body: json({ completed }),
  });

// Class admin edits.
export const updateTopic = (topicId: string, body: { name?: string; summary?: string }) =>
  apiFetch<void>(`/topics/${topicId}`, { method: "PATCH", body: json(body) });

export const deleteTopic = (topicId: string) =>
  apiFetch<void>(`/topics/${topicId}`, { method: "DELETE" });

export const mergeTopics = (topicId: string, withTopicId: string) =>
  apiFetch<void>(`/topics/${topicId}/merge`, {
    method: "POST",
    body: json({ with_topic_id: withTopicId }),
  });

export const splitTopic = (topicId: string, atPage: number, name: string) =>
  apiFetch<void>(`/topics/${topicId}/split`, {
    method: "POST",
    body: json({ at_page: atPage, name }),
  });

export const reorderTopics = (courseId: string, topicIds: string[]) =>
  apiFetch<void>(`/courses/${courseId}/roadmap/order`, {
    method: "PUT",
    body: json({ topic_ids: topicIds }),
  });

export const rebuildRoadmap = (courseId: string, materialIds?: string[]) =>
  apiFetch<{ files: number }>(`/courses/${courseId}/roadmap/generate`, {
    method: "POST",
    body: json(materialIds ? { material_ids: materialIds } : {}),
  });
