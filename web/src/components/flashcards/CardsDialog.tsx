"use client";

import { useEffect, useRef } from "react";
import type { SlideRange } from "@/lib/api/review";
import type { Citation } from "@/lib/api/types";
import { MakeFlashcards } from "./MakeFlashcards";

/** The slides a chat answer came from: its first file, and the slides of
 * that file it cited (ranges that touch are joined). */
export function cardSource(citations: Citation[]) {
  const first = citations[0];
  if (!first) return null;
  const ranges: SlideRange[] = [];
  const cited = citations
    .filter((c) => c.material_id === first.material_id)
    .map((c) => ({ from: c.page_start, to: c.page_end }))
    .sort((a, b) => a.from - b.from);
  for (const r of cited) {
    const last = ranges[ranges.length - 1];
    if (last && r.from <= last.to + 1) last.to = Math.max(last.to, r.to);
    else ranges.push({ ...r });
  }
  return {
    materialId: first.material_id,
    fileName: first.file_name,
    ranges: ranges.slice(0, 5),
  };
}

/** "Make flashcards" from a chat answer, in a window over the chat. */
export function CardsDialog({
  source,
  onClose,
}: {
  source: NonNullable<ReturnType<typeof cardSource>>;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (dialog.current && !dialog.current.open) dialog.current.showModal();
  }, []);

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      onClick={(e) => e.target === dialog.current && dialog.current?.close()}
      aria-label="Make flashcards"
      className="m-auto max-h-[85dvh] w-[min(36rem,calc(100vw-2rem))] overflow-y-auto rounded-2xl bg-stone-50 p-0 shadow-xl backdrop:bg-stone-900/50"
    >
      <div className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-stone-200 bg-white px-5 py-3">
        <p className="min-w-0 truncate text-sm font-semibold text-ink">
          🃏 Flashcards from {source.fileName}
        </p>
        <button
          type="button"
          onClick={() => dialog.current?.close()}
          className="rounded-lg px-2 py-1 text-sm text-stone-500 hover:bg-stone-100"
        >
          ✕ Close
        </button>
      </div>
      <div className="p-5">
        <MakeFlashcards materialId={source.materialId} ranges={source.ranges} />
      </div>
    </dialog>
  );
}
