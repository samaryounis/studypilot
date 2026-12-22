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

/** How much of the chat a summary covers, and what the buttons call it. */
export const RANGES = [
  { days: 1, label: "Last day", heading: "Last day" },
  { days: 2, label: "2 days", heading: "Last 2 days" },
  { days: 3, label: "3 days", heading: "Last 3 days" },
  { days: 7, label: "Week", heading: "Last week" },
  { days: 14, label: "2 weeks", heading: "Last 2 weeks" },
  { days: 30, label: "Month", heading: "Last month" },
] as const;
export type RangeDays = (typeof RANGES)[number]["days"];

export const summarize = (courseId: string, days: RangeDays) =>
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
