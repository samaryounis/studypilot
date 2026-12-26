"use client";

import { useEffect, useRef, useState } from "react";
import { left, useUsage } from "@/hooks/useAccess";
import { useChat } from "@/hooks/useChat";
import { useHeartbeat } from "@/hooks/useHeartbeat";
import { useMaterials } from "@/hooks/useMaterials";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Field";
import { Spinner } from "@/components/ui/Feedback";
import { ChatInput } from "./ChatInput";
import { FollowUps } from "./FollowUps";
import { MessageBubble } from "./MessageBubble";

export function ChatPanel({ courseId }: { courseId: string }) {
  const chat = useChat(courseId);
  const materials = useMaterials(courseId);
  useHeartbeat(courseId); // asking the tutor is studying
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
  const streamed =
    last?.role === "assistant" && last.status === "streaming"
      ? last.text.length
      : 0;
  const lastId = last?.id;
  useEffect(() => {
    const el = list.current;
    if (el && el.scrollHeight - el.scrollTop - el.clientHeight < 250) {
      el.scrollTop = el.scrollHeight;
    }
  }, [streamed, lastId]);

  const ready = materials.data?.filter((m) => m.status === "ready") ?? [];

  // Quick replies follow a finished answer that came from the slides.
  const question = chat.messages.at(-2);
  const followUp =
    last?.role === "assistant" &&
    last.status === "done" &&
    (last.response.status === "answered" ||
      last.response.status === "partial") &&
    question?.role === "user"
      ? { question: question.text, citations: last.response.citations }
      : null;
  const send = (text: string) => chat.send(text, materialId || undefined);
  const usage = useUsage();
  const questionsLeft = usage.data
    ? left(usage.data.questions_used, usage.data.questions_limit)
    : null;
  const small =
    "h-9 w-auto rounded-xl border-stone-100 bg-stone-50 text-[13px]";

  function confirmDelete() {
    if (!chat.threadId) return;
    if (
      window.confirm(
        "Delete this conversation? Its messages will be removed for good.",
      )
    ) {
      chat.deleteChat(chat.threadId);
    }
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex shrink-0 flex-wrap items-center gap-2 px-5 pt-4 sm:px-6">
        <Select
          value={chat.threadId ?? ""}
          onChange={(e) =>
            e.target.value ? chat.open(e.target.value) : chat.newChat()
          }
          aria-label="Conversation"
          className={`min-w-0 flex-1 sm:max-w-[14rem] sm:flex-none ${small}`}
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
          className="px-3"
        >
          <span className="sm:hidden">+ New</span>
          <span className="hidden sm:inline">New chat</span>
        </Button>
        {chat.threadId && (
          <Button
            variant="ghost"
            size="sm"
            onClick={confirmDelete}
            disabled={chat.isDeleting || chat.isSending}
            aria-label="Delete chat"
            title="Delete chat"
            className="px-2.5 sm:px-3.5"
          >
            <TrashIcon />
            <span className="hidden sm:inline">Delete chat</span>
          </Button>
        )}
        <Select
          value={materialId}
          onChange={(e) => setMaterialId(e.target.value)}
          aria-label="Search in"
          className={`max-w-[6.5rem] sm:ms-auto ${small} sm:max-w-[14rem]`}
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
        className="flex min-h-48 flex-1 flex-col gap-[18px] overflow-y-auto overscroll-contain px-5 py-6 sm:px-6"
      >
        {chat.isLoading ? (
          <p className="flex justify-center py-16 text-stone-500">
            <Spinner />
          </p>
        ) : chat.messages.length === 0 ? (
          <p className="py-16 text-center text-sm text-stone-500">
            Ask anything about your slides. Every answer links to the slide it
            came from,
            <br className="hidden sm:block" /> and if the answer isn’t in your
            slides, it says so.
            <br />
            Your conversations are saved until you delete them.
            <br />
            <span className="mt-3 inline-block">
              It can also keep your planner: try “remind me to study chapter 3
              tomorrow at 8”. Or ask “where do I start?” to study the course
              with it, a few slides at a time.
            </span>
          </p>
        ) : (
          <>
            {chat.messages.map((m) => (
              <MessageBubble key={m.id} message={m} />
            ))}
            {followUp && (
              <FollowUps
                question={followUp.question}
                citations={followUp.citations}
                onSend={send}
                disabled={chat.isSending}
              />
            )}
          </>
        )}
      </div>

      <div className="shrink-0 border-t border-stone-100 px-4 py-4 sm:px-5">
        <div className="mb-2.5 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => send("What's due?")}
            disabled={chat.isSending || questionsLeft === 0}
            className="rounded-full border border-stone-200 bg-white px-3 py-1.5 text-xs font-semibold text-stone-700 hover:border-brand-300 hover:text-brand-700 disabled:opacity-50"
          >
            📅 What&apos;s due?
          </button>
          <button
            type="button"
            onClick={() => send("Where do I start?")}
            disabled={chat.isSending || questionsLeft === 0}
            className="rounded-full border border-stone-200 bg-white px-3 py-1.5 text-xs font-semibold text-stone-700 hover:border-brand-300 hover:text-brand-700 disabled:opacity-50"
          >
            📖 Where do I start?
          </button>
        </div>
        <ChatInput
          onSend={send}
          disabled={chat.isSending || questionsLeft === 0}
        />
        {/* No count while questions are left: only why sending is off. */}
        {questionsLeft === 0 && (
          <p className="mt-2 text-xs text-stone-500" aria-live="polite">
            You’ve asked today’s questions. You can ask more after midnight.
          </p>
        )}
      </div>
    </div>
  );
}

function TrashIcon() {
  return (
    <svg
      width="15"
      height="15"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14" />
    </svg>
  );
}
