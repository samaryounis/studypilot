"use client";

import { useEffect, useRef, useState } from "react";
import { useChat } from "@/hooks/useChat";
import { useMaterials } from "@/hooks/useMaterials";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Field";
import { Spinner } from "@/components/ui/Feedback";
import { ChatInput } from "./ChatInput";
import { MessageBubble } from "./MessageBubble";

export function ChatPanel({ courseId }: { courseId: string }) {
  const chat = useChat(courseId);
  const materials = useMaterials(courseId);
  const [materialId, setMaterialId] = useState("");
  const list = useRef<HTMLDivElement>(null); // the part that scrolls

  useEffect(() => {
    const el = list.current;
    el?.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [chat.messages.length, chat.threadId]);

  // While a reply is written, keep its end in view, unless the student has
  // scrolled up to read something else.
  const last = chat.messages.at(-1);
  // (the saved reply, which adds the sources, counts as a change too).
  const streamed = last?.role === "assistant" && last.status === "streaming" ? last.text.length : 0;
  const lastId = last?.id;
  useEffect(() => {
    const el = list.current;
    if (el && el.scrollHeight - el.scrollTop - el.clientHeight < 250) {
      el.scrollTop = el.scrollHeight;
    }
  }, [streamed, lastId]);

  const ready = materials.data?.filter((m) => m.status === "ready") ?? [];

  function confirmDelete() {
    if (!chat.threadId) return;
    if (window.confirm("Delete this conversation? Its messages will be removed for good.")) {
      chat.deleteChat(chat.threadId);
    }
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <Select
          value={chat.threadId ?? ""}
          onChange={(e) => (e.target.value ? chat.open(e.target.value) : chat.newChat())}
          aria-label="Conversation"
          className="w-auto max-w-xs"
        >
          {chat.threadId === null && <option value="">New conversation</option>}
          {chat.threads.map((t) => (
            <option key={t.id} value={t.id}>
              {t.title ?? "New conversation"}
            </option>
          ))}
        </Select>
        <Button
          variant="secondary"
          size="sm"
          onClick={chat.newChat}
          disabled={chat.threadId === null || chat.isSending}
        >
          New chat
        </Button>
        {chat.threadId && (
          <Button
            variant="ghost"
            size="sm"
            onClick={confirmDelete}
            disabled={chat.isDeleting || chat.isSending}
          >
            Delete chat
          </Button>
        )}
        <Select
          value={materialId}
          onChange={(e) => setMaterialId(e.target.value)}
          aria-label="Search in"
          className="ms-auto w-auto max-w-xs"
        >
          <option value="">All files</option>
          {ready.map((m) => (
            <option key={m.id} value={m.id}>
              {m.file_name}
            </option>
          ))}
        </Select>
      </div>

      <div
        ref={list}
        className="min-h-48 flex-1 space-y-3 overflow-y-auto overscroll-contain rounded-xl bg-stone-100/60 p-4"
      >
        {chat.isLoading ? (
          <p className="flex justify-center py-16 text-stone-500">
            <Spinner />
          </p>
        ) : chat.messages.length === 0 ? (
          <p className="py-16 text-center text-sm text-stone-500">
            Ask anything about your slides. Every answer links to the slide it came from,
            <br className="hidden sm:block" /> and if the answer isn’t in your slides, it says so.
            <br />
            Your conversations are saved until you delete them.
          </p>
        ) : (
          chat.messages.map((m) => <MessageBubble key={m.id} message={m} />)
        )}
      </div>

      <ChatInput
        onSend={(text) => chat.send(text, materialId || undefined)}
        disabled={chat.isSending}
      />
    </div>
  );
}
