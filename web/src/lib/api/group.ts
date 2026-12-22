import { apiFetch } from "./client";
import type {
  AcceptResult,
  ChatImport,
  ChatSummary,
  GroupState,
} from "./types";

export const getGroup = (courseId: string) =>
  apiFetch<GroupState>(`/courses/${courseId}/group`);

/** An exported chat file (.txt, .zip or .json), or pasted messages. */
export function importChat(
  courseId: string,
  input: { file: File } | { text: string },
) {
  const form = new FormData();
  if ("file" in input) form.append("file", input.file);
  else form.append("text", input.text);
  return apiFetch<ChatImport>(`/courses/${courseId}/chat-imports`, {
    method: "POST",
    body: form,
  });
}

export const deleteChatImport = (importId: string) =>
  apiFetch<void>(`/chat-imports/${importId}`, { method: "DELETE" });

export const summarize = (courseId: string, days: number) =>
  apiFetch<ChatSummary>(`/courses/${courseId}/summaries`, {
    method: "POST",
    body: JSON.stringify({ days }),
  });

export const acceptItem = (itemId: string) =>
  apiFetch<AcceptResult>(`/summary-items/${itemId}/accept`, { method: "POST" });
export const dismissItem = (itemId: string) =>
  apiFetch<void>(`/summary-items/${itemId}/dismiss`, { method: "POST" });
export const restoreItem = (itemId: string) =>
  apiFetch<void>(`/summary-items/${itemId}/restore`, { method: "POST" });
