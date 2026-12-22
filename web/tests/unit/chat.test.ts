import { describe, expect, it } from "vitest";
import { toChatMessage } from "@/hooks/useChat";
import type { ChatMessageOut } from "@/lib/api/types";

const base = {
  citations: [],
  actions: [],
  missing_info: null,
  created_at: "2026-01-01T00:00:00Z",
};

describe("toChatMessage", () => {
  it("draws a saved question as the student's bubble", () => {
    const m: ChatMessageOut = {
      ...base,
      id: "1",
      role: "user",
      content: "hi",
      status: null,
    };
    expect(toChatMessage(m)).toEqual({ id: "1", role: "user", text: "hi" });
  });

  it("draws a saved reply with its status, so not-found and chat look right", () => {
    const m: ChatMessageOut = {
      ...base,
      id: "2",
      role: "assistant",
      content: "Hello!",
      status: "chat",
    };
    expect(toChatMessage(m)).toEqual({
      id: "2",
      role: "assistant",
      status: "done",
      response: {
        status: "chat",
        answer: "Hello!",
        citations: [],
        missing_info: null,
        actions: [],
      },
    });
  });

  it("keeps what a planner reply added, for its Undo buttons", () => {
    const action = {
      id: "t1",
      kind: "task" as const,
      title: "Study",
      when: "Tomorrow at 8:00 PM",
      reminder: true,
    };
    const m: ChatMessageOut = {
      ...base,
      id: "3",
      role: "assistant",
      content: "Added to your planner:",
      status: "planner",
      actions: [action],
    };
    const drawn = toChatMessage(m);
    expect(
      drawn.role === "assistant" &&
        drawn.status === "done" &&
        drawn.response.actions,
    ).toEqual([action]);
  });
});
