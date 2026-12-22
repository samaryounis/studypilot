"use client";

import { Button } from "@/components/ui/Button";
import { ErrorNote } from "@/components/ui/Feedback";
import { useGroupActions } from "@/hooks/useGroup";
import type { ChatImport } from "@/lib/api/types";
import { cn } from "@/lib/cn";

const dayMonth = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
});

const APPS = {
  whatsapp: { label: "WhatsApp", style: "bg-emerald-50 text-emerald-800" },
  telegram: { label: "Telegram", style: "bg-sky-50 text-sky-800" },
} as const;

/** The student's imported chats: app, name, how much of it, when it goes. */
export function ChatList({ chats }: { chats: ChatImport[] }) {
  const { deleteChat } = useGroupActions();
  return (
    <div className="space-y-2">
      <ul className="divide-y divide-stone-100 rounded-xl border border-stone-200">
        {chats.map((chat) => {
          const app = APPS[chat.app];
          return (
            <li
              key={chat.id}
              className="flex flex-wrap items-center gap-x-3 gap-y-1.5 px-4 py-3 text-sm"
            >
              <span
                className={cn(
                  "rounded-full px-2 py-0.5 text-[11px] font-bold",
                  app.style,
                )}
              >
                {app.label}
              </span>
              <b dir="auto" className="min-w-0 max-w-64 truncate text-ink">
                {chat.name}
              </b>
              <span className="text-stone-600">
                {chat.message_count.toLocaleString()}{" "}
                {chat.message_count === 1 ? "message" : "messages"} ·{" "}
                {dayMonth.format(new Date(chat.first_at))} –{" "}
                {dayMonth.format(new Date(chat.last_at))}
              </span>
              <span className="text-xs text-stone-500">
                Deleted automatically on{" "}
                {dayMonth.format(new Date(chat.expires_at))}
              </span>
              <Button
                variant="ghost"
                size="sm"
                className="ms-auto"
                disabled={deleteChat.isPending}
                onClick={() =>
                  window.confirm(
                    `Delete “${chat.name}” now? The summary stays.`,
                  ) && deleteChat.mutate(chat.id)
                }
              >
                Delete
              </Button>
            </li>
          );
        })}
      </ul>
      {deleteChat.isError && <ErrorNote error={deleteChat.error} />}
    </div>
  );
}
