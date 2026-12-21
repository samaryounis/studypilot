"use client";

import { useState } from "react";
import type { Citation } from "@/lib/api/types";
import { uniqueSources } from "@/lib/citations";
import { pageLabel } from "@/lib/format";
import { SlideDialog } from "@/components/viewer/SlideDialog";

/**
 * The sources of an answer, once, under it: one small link per slide. A link
 * opens the slide in a window over the chat, so the conversation stays put.
 */
export function SourceList({ citations }: { citations: Citation[] }) {
  const [open, setOpen] = useState<Citation | null>(null);
  const sources = uniqueSources(citations);
  if (sources.length === 0) return null;
  return (
    <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-stone-100 pt-2.5 text-xs">
      <span className="text-stone-400">Source{sources.length > 1 ? "s" : ""}:</span>
      {sources.map((c) => (
        <button
          key={c.marker}
          type="button"
          onClick={() => setOpen(c)}
          className="rounded-md bg-stone-100 px-2 py-0.5 text-stone-600 hover:bg-brand-100 hover:text-brand-700"
        >
          {c.file_name} · {pageLabel(c.page_start, c.page_end)}
        </button>
      ))}
      {open && <SlideDialog citation={open} onClose={() => setOpen(null)} />}
    </div>
  );
}
