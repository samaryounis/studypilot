"use client";

import { useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { ErrorNote } from "@/components/ui/Feedback";
import { Textarea } from "@/components/ui/Field";
import { useGroupActions } from "@/hooks/useGroup";
import type { ChatImport } from "@/lib/api/types";

/**
 * Bring in a class group chat: an exported file (WhatsApp .txt or .zip,
 * Telegram .json) or pasted messages. Says plainly what happens to the
 * messages before anything is sent. `more`: the student has chats already.
 */
export function ImportBox({
  more = false,
  onDone,
  onCancel,
}: {
  more?: boolean;
  onDone?: (chat: ChatImport) => void;
  onCancel?: () => void;
}) {
  const { importChat } = useGroupActions();
  const [paste, setPaste] = useState(false);
  const [text, setText] = useState("");
  const file = useRef<HTMLInputElement>(null);

  const send = (input: { file: File } | { text: string }) =>
    importChat.mutate(input, {
      onSuccess: (chat) => {
        setText("");
        onDone?.(chat);
      },
    });

  return (
    <div className="rounded-2xl border border-dashed border-stone-300 bg-stone-50/60 p-5">
      <h3 className="font-bold text-ink">
        {more ? "Add or update a group chat" : "Import your group chat"}
      </h3>
      <p className="mt-1 text-sm text-stone-600">
        {more
          ? "Add another group, or upload a newer export of one you have: it replaces the old one."
          : "Export the chat from WhatsApp or Telegram and upload it here. Got both? Add the other one next: one summary reads them all."}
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
        {onCancel && (
          <Button
            variant="ghost"
            onClick={onCancel}
            disabled={importChat.isPending}
          >
            Cancel
          </Button>
        )}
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
            placeholder="Paste messages copied from WhatsApp or Telegram…"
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
            <b>Telegram Desktop (on a computer):</b> open the group → ⋮ → Export
            chat history → untick the media → format &quot;Machine-readable
            JSON&quot;. Upload the result.json file.
          </li>
          <li>
            <b>Telegram, right away:</b> in Telegram Desktop select the messages
            (up to 100 at a time), press Ctrl+C, then paste them with &quot;Or
            paste messages&quot;.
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
        “Delete chat”). Only you can see your chat and its summaries.
      </p>
    </div>
  );
}
