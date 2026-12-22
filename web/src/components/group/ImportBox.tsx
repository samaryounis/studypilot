"use client";

import { useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { ErrorNote } from "@/components/ui/Feedback";
import { Textarea } from "@/components/ui/Field";
import { useGroupActions } from "@/hooks/useGroup";

/**
 * Bring in the class group chat: an exported file (WhatsApp .txt or .zip,
 * Telegram .json) or pasted messages. Says plainly what happens to the
 * messages before anything is sent.
 */
export function ImportBox({
  courseId,
  onDone,
}: {
  courseId: string;
  onDone?: () => void;
}) {
  const { importChat } = useGroupActions(courseId);
  const [paste, setPaste] = useState(false);
  const [text, setText] = useState("");
  const file = useRef<HTMLInputElement>(null);

  const send = (input: { file: File } | { text: string }) =>
    importChat.mutate(input, {
      onSuccess: () => {
        setText("");
        onDone?.();
      },
    });

  return (
    <div className="rounded-2xl border border-dashed border-stone-300 bg-stone-50/60 p-5">
      <h3 className="font-bold text-ink">Import your group chat</h3>
      <p className="mt-1 text-sm text-stone-600">
        Export the chat from WhatsApp or Telegram and upload it here. We&apos;ll
        pull out deadlines, things to do and announcements from the last days.
      </p>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <input
          ref={file}
          type="file"
          accept=".txt,.zip,.json,text/plain,application/zip,application/json"
          className="hidden"
          aria-label="Chat file"
          onChange={(e) => {
            const chosen = e.target.files?.[0];
            if (chosen) send({ file: chosen });
            e.target.value = "";
          }}
        />
        <Button
          onClick={() => file.current?.click()}
          disabled={importChat.isPending}
        >
          {importChat.isPending ? "Reading the chat…" : "Choose chat file"}
        </Button>
        <Button
          variant="ghost"
          onClick={() => setPaste((p) => !p)}
          disabled={importChat.isPending}
        >
          {paste ? "Hide paste box" : "Or paste messages"}
        </Button>
      </div>

      {paste && (
        <form
          className="mt-3"
          onSubmit={(e) => {
            e.preventDefault();
            if (text.trim()) send({ text });
          }}
        >
          <Textarea
            dir="auto"
            rows={6}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder={"21/12/2026, 21:41 - Name: message…"}
            aria-label="Pasted messages"
          />
          <Button
            type="submit"
            size="sm"
            className="mt-2"
            disabled={!text.trim() || importChat.isPending}
          >
            Import pasted messages
          </Button>
        </form>
      )}

      {importChat.isError && (
        <div className="mt-3">
          <ErrorNote error={importChat.error} />
        </div>
      )}

      <details className="mt-4 text-sm text-stone-600">
        <summary className="cursor-pointer font-semibold text-stone-700">
          How do I export a chat?
        </summary>
        <ul className="mt-2 list-disc space-y-1 ps-5">
          <li>
            <b>WhatsApp (Android):</b> open the group → ⋮ → More → Export chat →
            Without media.
          </li>
          <li>
            <b>WhatsApp (iPhone):</b> open the group → tap its name → Export
            chat → Without media.
          </li>
          <li>
            <b>Telegram Desktop:</b> open the group → ⋮ → Export chat history →
            format JSON.
          </li>
        </ul>
        <p className="mt-2">
          Save the file, then choose it here (.txt, .zip or .json).
        </p>
      </details>

      <p className="mt-4 rounded-xl bg-white px-3 py-2.5 text-xs leading-relaxed text-stone-600">
        🔒 <b>Privacy:</b> phone numbers and emails are removed before anything
        is saved. The messages are sent to Google&apos;s AI only to write the
        summary, and are deleted automatically after 30 days (or now, with
        “Delete chat”). Only people in this course can see the summary.
      </p>
    </div>
  );
}
