import { apiFetch, json } from "./client";
import type { Roadmap } from "./types";

export const getRoadmap = (courseId: string) =>
  apiFetch<Roadmap>(`/courses/${courseId}/roadmap`);

export const completeTopic = (topicId: string, completed: boolean) =>
  apiFetch<void>(`/topics/${topicId}/complete`, {
    method: "POST",
    body: json({ completed }),
  });
