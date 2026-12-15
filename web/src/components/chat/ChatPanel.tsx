"use client";

import { useEffect, useRef, useState } from "react";
import { useAsk } from "@/hooks/useAsk";
import { useMaterials } from "@/hooks/useMaterials";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Field";
import { ChatInput } from "./ChatInput";
import { MessageBubble } from "./MessageBubble";

export function ChatPanel({ courseId }: { courseId: string }) {
  const { messages, send, isAsking, clear } = useAsk(courseId);
  const materials = useMaterials(courseId);
  const [materialId, setMaterialId] = useState("");
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length]);

  const ready = materials.data?.filter((m) => m.status === "ready") ?? [];

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <Select
          value={materialId}
          onChange={(e) => setMaterialId(e.target.value)}
          aria-label="Search in"
          className="w-auto max-w-xs"
        >
          <option value="">All files</option>
          {ready.map((m) => (
            <option key={m.id} value={m.id}>
              {m.file_name}
            </option>
          ))}
        </Select>
        {messages.length > 0 && (
          <Button variant="ghost" size="sm" onClick={clear}>
            Clear chat
          </Button>
        )}
      </div>

      <div className="min-h-64 space-y-3 rounded-xl bg-stone-100/60 p-4">
        {messages.length === 0 ? (
          <p className="py-16 text-center text-sm text-stone-500">
            Ask anything about your slides. Every answer links to the slide it came from,
            <br className="hidden sm:block" /> and if the answer isn’t in your slides, it says so.
          </p>
        ) : (
          messages.map((m) => <MessageBubble key={m.id} message={m} />)
        )}
        <div ref={bottom} />
      </div>

      <ChatInput onSend={(text) => send(text, materialId || undefined)} disabled={isAsking} />
    </div>
  );
}
