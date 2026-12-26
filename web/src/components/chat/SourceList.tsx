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

/**
 * The slides she asked for ("show me the slides about X"): one row per run
 * of slides, under their titles, in the order of the course. A row opens the
 * slides in the same window over the chat as a source chip.
 */
export function SlideLinks({ citations }: { citations: Citation[] }) {
  const [open, setOpen] = useState<Citation | null>(null);
  if (citations.length === 0) return null;
  return (
    <div className="mt-3">
      <ul className="flex flex-col gap-2" aria-label="Slides">
        {citations.map((c) => (
          <li key={c.marker}>
            <button
              type="button"
              onClick={() => setOpen(c)}
              className="flex w-full items-start gap-2.5 rounded-xl bg-white px-3 py-2.5 text-start ring-1 ring-stone-200 transition-shadow hover:ring-2 hover:ring-brand-500"
            >
              <span className="mt-0.5 shrink-0">
                <SlideIcon />
              </span>
              <span className="min-w-0">
                <span className="block break-words text-xs font-bold text-ink">
                  {c.file_name} · {pageLabel(c.page_start, c.page_end)}
                </span>
                {c.snippet && (
                  <span
                    dir="auto"
                    className="mt-0.5 line-clamp-2 text-xs text-stone-500"
                  >
                    {c.snippet}
                  </span>
                )}
              </span>
            </button>
          </li>
        ))}
      </ul>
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
