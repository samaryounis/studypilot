// Chat UI state that is not on the server. Conversations themselves are saved
// by the backend (React Query loads them); this store only keeps:
// - which conversation is open in each course (it survives switching tabs or
//   opening a cited slide and coming back), and
// - the message being sent right now and its reply as it is written, shown
//   until the server has saved them.
import { create } from "zustand";
import type { ChatAction, ChatMessageOut } from "@/lib/api/types";

/** A saved reply: from the slides (with sources) or about the planner (with actions). */
export type ChatReply = {
  status: NonNullable<ChatMessageOut["status"]>;
  answer: string;
  citations: ChatMessageOut["citations"];
  missing_info: string | null;
  actions: ChatAction[];
};

export type ChatMessage =
  | { id: string; role: "user"; text: string }
  | { id: string; role: "assistant"; status: "pending" }
  | { id: string; role: "assistant"; status: "streaming"; text: string }
  | { id: string; role: "assistant"; status: "done"; response: ChatReply }
  | { id: string; role: "assistant"; status: "error"; error: string };

/** undefined: the most recent conversation; null: a new one, not saved yet. */
export type ActiveThread = string | null | undefined;

/** A message on its way: the student's text and a pending (or error) reply. */
export type Outgoing = { threadId: string | null; messages: ChatMessage[] };

type ChatState = {
  active: Record<string, ActiveThread>;
  outgoing: Record<string, Outgoing | undefined>;
  setActive: (courseId: string, threadId: ActiveThread) => void;
  setOutgoing: (courseId: string, outgoing: Outgoing | undefined) => void;
};

export const useChatStore = create<ChatState>((set) => ({
  active: {},
  outgoing: {},
  setActive: (courseId, threadId) =>
    set((s) => ({ active: { ...s.active, [courseId]: threadId } })),
  setOutgoing: (courseId, outgoing) =>
    set((s) => ({ outgoing: { ...s.outgoing, [courseId]: outgoing } })),
}));
