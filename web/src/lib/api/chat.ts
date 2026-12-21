import { ApiError, apiFetch, apiStream, json } from "./client";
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

/**
 * Sends a message and reads the reply while it is written: onText gets the
 * whole text so far (it can start over when the model retries). Resolves with
 * the saved messages, like sendMessage.
 */
export async function streamMessage(
  threadId: string,
  content: string,
  materialId: string | undefined,
  onText: (text: string) => void,
): Promise<SendMessageOut> {
  let text = "";
  let result: SendMessageOut | undefined;
  let failure: ApiError | undefined;
  await apiStream(
    `/chat/threads/${threadId}/messages/stream`,
    { method: "POST", body: json({ content, material_id: materialId }) },
    (name, data) => {
      if (name === "token") onText((text += (data as { text: string }).text));
      else if (name === "reset") onText((text = ""));
      else if (name === "done") result = data as SendMessageOut;
      else if (name === "error") {
        const { code, message } = data as { code: string; message: string };
        failure = new ApiError(code, message, 0);
      }
    },
  );
  if (failure) throw failure;
  if (!result) throw new ApiError("network_error", "The reply was cut off. Please try again.", 0);
  return result;
}

export const deleteThread = (threadId: string) =>
  apiFetch<void>(`/chat/threads/${threadId}`, { method: "DELETE" });
