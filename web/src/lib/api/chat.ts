import { apiFetch, json } from "./client";
import type { ChatMessageOut, ChatThread, SendMessageOut } from "./types";

export const listThreads = (courseId: string) =>
  apiFetch<ChatThread[]>(`/chat/threads?course_id=${encodeURIComponent(courseId)}`);

export const createThread = (courseId: string) =>
  apiFetch<ChatThread>("/chat/threads", { method: "POST", body: json({ course_id: courseId }) });

export const listMessages = (threadId: string) =>
  apiFetch<ChatMessageOut[]>(`/chat/threads/${threadId}/messages`);

export const sendMessage = (threadId: string, content: string, materialId?: string) =>
  apiFetch<SendMessageOut>(`/chat/threads/${threadId}/messages`, {
    method: "POST",
    body: json({ content, material_id: materialId }),
  });

export const deleteThread = (threadId: string) =>
  apiFetch<void>(`/chat/threads/${threadId}`, { method: "DELETE" });
