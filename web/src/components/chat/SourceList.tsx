"use client";

import { useState } from "react";
import type { Citation } from "@/lib/api/types";
import { uniqueSources } from "@/lib/citations";
import { pageLabel } from "@/lib/format";
import { SlideDialog } from "@/components/viewer/SlideDialog";

/**
 * The sources of an answer, once, under it: one small chip per slide. A chip
 * opens the slide in a window over the chat, so the conversation stays put.
 */
export function SourceList({ citations }: { citations: Citation[] }) {
  const [open, setOpen] = useState<Citation | null>(null);
  const sources = uniqueSources(citations);
  if (sources.length === 0) return null;
  return (
    <div className="mt-3 flex flex-wrap items-center gap-1.5" aria-label="Sources">
      {sources.map((c) => (
        <button
          key={c.marker}
          type="button"
          onClick={() => setOpen(c)}
          className="inline-flex items-center gap-1.5 rounded-[9px] bg-white px-2.5 py-[5px] text-xs font-bold text-ink ring-1 ring-stone-200 transition-shadow hover:ring-2 hover:ring-brand-500"
        >
          <SlideIcon />
          {c.file_name} · {pageLabel(c.page_start, c.page_end)}
        </button>
      ))}
      {open && <SlideDialog citation={open} onClose={() => setOpen(null)} />}
    </div>
  );
}

function SlideIcon() {
  return (
    <svg
      width="13"
      height="13"
      viewBox="0 0 24 24"
      fill="none"
      stroke="var(--color-brand-500)"
      strokeWidth="2.4"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <rect x="3" y="4" width="18" height="14" rx="2" />
      <path d="M8 21h8" />
    </svg>
  );
}
