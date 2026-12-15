// Chat history per course, kept in memory. Why zustand and not React Query:
// these messages never come from the server (the MVP has no chat threads), and
// they must survive switching tabs or opening a cited slide and coming back.
import { create } from "zustand";
import type { AskResponse } from "@/lib/api/types";

export type ChatMessage =
  | { id: string; role: "user"; text: string }
  | { id: string; role: "assistant"; status: "pending" }
  | { id: string; role: "assistant"; status: "done"; response: AskResponse }
  | { id: string; role: "assistant"; status: "error"; error: string };

type ChatState = {
  byCourse: Record<string, ChatMessage[]>;
  append: (courseId: string, message: ChatMessage) => void;
  replace: (courseId: string, id: string, message: ChatMessage) => void;
  clear: (courseId: string) => void;
};

export const useChatStore = create<ChatState>((set) => ({
  byCourse: {},
  append: (courseId, message) =>
    set((s) => ({
      byCourse: { ...s.byCourse, [courseId]: [...(s.byCourse[courseId] ?? []), message] },
    })),
  replace: (courseId, id, message) =>
    set((s) => ({
      byCourse: {
        ...s.byCourse,
        [courseId]: (s.byCourse[courseId] ?? []).map((m) => (m.id === id ? message : m)),
      },
    })),
  clear: (courseId) => set((s) => ({ byCourse: { ...s.byCourse, [courseId]: [] } })),
}));
