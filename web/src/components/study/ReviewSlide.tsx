"use client";

import { useState } from "react";
import type { Citation, Verdict } from "@/lib/api/types";
import { pageLabel } from "@/lib/format";
import type { Tone } from "@/components/ui/Badge";
import { SlideDialog } from "@/components/viewer/SlideDialog";

export const VERDICT_TONE: Record<Verdict, Tone> = {
  correct: "good",
  partially_correct: "partial",
  wrong: "bad",
};

/** Opens the source slide over the quiz (not a new tab or page), so the quiz
 * is exactly where it was when the window closes. */
export function ReviewSlide({
  citation,
  label,
}: {
  citation: Citation;
  label?: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="inline-block text-start text-sm text-brand-600 hover:underline"
      >
        {label ?? (
          <>
            Review {citation.file_name}, {pageLabel(citation.page_start, citation.page_end)} →
          </>
        )}
      </button>
      {open && <SlideDialog citation={citation} onClose={() => setOpen(false)} />}
    </>
  );
}
