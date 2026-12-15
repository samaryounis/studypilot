import { useMutation } from "@tanstack/react-query";
import { ApiError } from "@/lib/api/client";
import { ask } from "@/lib/api/search";
import { useChatStore } from "@/stores/chatStore";

let counter = 0;
const nextId = () => `m${Date.now()}-${counter++}`;

/** The chat for one course: its messages, and send() to ask a new question. */
export function useAsk(courseId: string) {
  const messages = useChatStore((s) => s.byCourse[courseId]) ?? [];
  const { append, replace, clear } = useChatStore.getState();

  const mutation = useMutation({
    mutationFn: (vars: { question: string; materialId?: string; replyId: string }) =>
      ask({ question: vars.question, course_id: courseId, material_id: vars.materialId }),
    onSuccess: (response, vars) =>
      replace(courseId, vars.replyId, { id: vars.replyId, role: "assistant", status: "done", response }),
    onError: (error, vars) =>
      replace(courseId, vars.replyId, {
        id: vars.replyId,
        role: "assistant",
        status: "error",
        error: error instanceof ApiError ? error.message : "Something went wrong.",
      }),
  });

  function send(question: string, materialId?: string) {
    const text = question.trim();
    if (!text || mutation.isPending) return;
    const replyId = nextId();
    append(courseId, { id: nextId(), role: "user", text });
    append(courseId, { id: replyId, role: "assistant", status: "pending" });
    mutation.mutate({ question: text, materialId, replyId });
  }

  return { messages, send, isAsking: mutation.isPending, clear: () => clear(courseId) };
}
