import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError } from "@/lib/api/client";
import {
  createThread,
  deleteThread,
  listMessages,
  listThreads,
  streamMessage,
} from "@/lib/api/chat";
import type { ChatMessageOut, ChatThread } from "@/lib/api/types";
import { keys } from "@/lib/queryKeys";
import { refreshUsage } from "./useAccess";
import { refreshProgress } from "./useProgress";
import { type ChatMessage, useChatStore } from "@/stores/chatStore";

let counter = 0;
const nextId = () => `local-${Date.now()}-${counter++}`;

/** A saved message, in the shape the chat bubbles draw. */
export function toChatMessage(m: ChatMessageOut): ChatMessage {
  if (m.role === "user") return { id: m.id, role: "user", text: m.content };
  return {
    id: m.id,
    role: "assistant",
    status: "done",
    response: {
      status: m.status ?? "answered",
      answer: m.content,
      citations: m.citations,
      missing_info: m.missing_info,
      actions: m.actions ?? [],
    },
  };
}

/**
 * The chat of one course. Conversations are saved on the server, so they are
 * still there after leaving the page, until the student deletes them.
 */
export function useChat(courseId: string) {
  const queryClient = useQueryClient();
  const active = useChatStore((s) => s.active[courseId]);
  const outgoing = useChatStore((s) => s.outgoing[courseId]);
  const { setActive, setOutgoing } = useChatStore.getState();

  const threads = useQuery({
    queryKey: keys.chatThreads(courseId),
    queryFn: () => listThreads(courseId),
  });
  // An open conversation that was deleted elsewhere falls back to the latest.
  const known = active && threads.data?.some((t) => t.id === active);
  const threadId: string | null =
    active === null ? null : known ? active! : (threads.data?.[0]?.id ?? null);

  const saved = useQuery({
    queryKey: keys.chatMessages(threadId ?? "none"),
    queryFn: () => listMessages(threadId!),
    enabled: threadId !== null,
  });

  const send = useMutation({
    mutationFn: async (vars: {
      text: string;
      materialId?: string;
      threadId: string | null;
    }) => {
      let id = vars.threadId;
      if (id === null) {
        // First message of a new conversation: save the conversation first.
        const thread = await createThread(courseId);
        id = thread.id;
        queryClient.setQueryData<ChatThread[]>(
          keys.chatThreads(courseId),
          (old) => [thread, ...(old ?? [])],
        );
        const current = useChatStore.getState().outgoing[courseId];
        if (current) setOutgoing(courseId, { ...current, threadId: id });
        setActive(courseId, id);
      }
      // The reply appears while it is written; the saved one replaces it.
      return streamMessage(id, vars.text, vars.materialId, (text) => {
        const current = useChatStore.getState().outgoing[courseId];
        if (!current) return;
        const [question, reply] = current.messages;
        setOutgoing(courseId, {
          ...current,
          messages: [
            question,
            text
              ? { id: reply.id, role: "assistant", status: "streaming", text }
              : { id: reply.id, role: "assistant", status: "pending" },
          ],
        });
      });
    },
    onSuccess: (result) => {
      const key = keys.chatMessages(result.thread.id);
      queryClient.setQueryData<ChatMessageOut[]>(key, (old) => [
        ...(old ?? []),
        result.user_message,
        result.assistant_message,
      ]);
      setOutgoing(courseId, undefined);
      // The chat may have added events or tasks: the planner lists refetch.
      if (result.assistant_message.status === "planner") {
        queryClient.invalidateQueries({ queryKey: ["planner"] });
      }
      // Or started a study session (or its quiz): the open ones refetch.
      if (result.assistant_message.status === "study") {
        queryClient.invalidateQueries({ queryKey: ["study"] });
      }
      queryClient.invalidateQueries({ queryKey: keys.chatThreads(courseId) });
      refreshProgress(queryClient); // asking counts as studying today
      refreshUsage(queryClient);
    },
    onError: (error) => {
      const current = useChatStore.getState().outgoing[courseId];
      if (current) {
        const message =
          error instanceof ApiError ? error.message : "Something went wrong.";
        setOutgoing(courseId, {
          threadId: current.threadId,
          messages: [
            current.messages[0],
            {
              id: nextId(),
              role: "assistant",
              status: "error",
              error:
                error instanceof ApiError && error.code === "exam_running"
                  ? `${message} Your question wasn't saved: send it again after the exam.`
                  : `${message} This message wasn't saved, so please send it again.`,
            },
          ],
        });
      }
      queryClient.invalidateQueries({ queryKey: keys.chatThreads(courseId) });
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => deleteThread(id),
    onSuccess: (_, id) => {
      queryClient.removeQueries({ queryKey: keys.chatMessages(id) });
      setActive(courseId, undefined);
      setOutgoing(courseId, undefined);
      return queryClient.invalidateQueries({
        queryKey: keys.chatThreads(courseId),
      });
    },
  });

  function sendText(question: string, materialId?: string) {
    const text = question.trim();
    if (!text || send.isPending) return;
    setOutgoing(courseId, {
      threadId,
      messages: [
        { id: nextId(), role: "user", text },
        { id: nextId(), role: "assistant", status: "pending" },
      ],
    });
    send.mutate({ text, materialId, threadId });
  }

  // A message being sent belongs to the conversation it was sent in.
  const messages: ChatMessage[] = [
    ...(threadId ? (saved.data ?? []).map(toChatMessage) : []),
    ...(outgoing && outgoing.threadId === threadId ? outgoing.messages : []),
  ];

  return {
    threads: threads.data ?? [],
    threadId,
    messages,
    isLoading: threads.isLoading || (threadId !== null && saved.isLoading),
    isSending: send.isPending,
    send: sendText,
    open: (id: string) => setActive(courseId, id),
    newChat: () => {
      setActive(courseId, null);
      if (!send.isPending) setOutgoing(courseId, undefined);
    },
    deleteChat: (id: string) => remove.mutate(id),
    isDeleting: remove.isPending,
  };
}
