"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Textarea } from "@/components/ui/Field";

const MAX = 1000;

export function ChatInput({
  onSend,
  disabled,
}: {
  onSend: (text: string) => void;
  disabled: boolean;
}) {
  const [text, setText] = useState("");

  function submit() {
    if (!text.trim() || disabled) return;
    onSend(text);
    setText("");
  }

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}
      className="flex items-end gap-2.5"
    >
      <Textarea
        dir="auto"
        rows={1}
        maxLength={MAX}
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          // Enter sends; Shift+Enter makes a new line.
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            submit();
          }
        }}
        placeholder="Ask anything about your slides…"
        aria-label="Your question"
        className="max-h-40 min-h-12 resize-none px-4 py-3 [field-sizing:content]"
      />
      <Button
        type="submit"
        disabled={disabled || !text.trim()}
        className="h-12 shrink-0 px-[22px] font-extrabold"
      >
        Ask
      </Button>
    </form>
  );
}
