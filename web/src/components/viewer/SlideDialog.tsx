"use client";

import { useEffect, useRef, useState } from "react";
import type { Citation } from "@/lib/api/types";
import { SlideContent } from "./SlideContent";

/**
 * The cited slide in a window over the current page. The page underneath
 * (a quiz in progress) is never left, so closing the window returns to it
 * exactly as it was. Closes with ✕, Esc, or a click outside.
 */
export function SlideDialog({ citation, onClose }: { citation: Citation; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [page, setPage] = useState(citation.page_start);

  useEffect(() => {
    // No close() on cleanup: it fires "close", which would report the window
    // as closed (React runs effects twice in development). Removing the
    // element closes it anyway.
    if (dialog.current && !dialog.current.open) dialog.current.showModal();
  }, []);

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      onClick={(e) => e.target === dialog.current && dialog.current?.close()}
      aria-label={`${citation.file_name}, slide ${page}`}
      className="m-auto max-h-[85dvh] w-[min(48rem,calc(100vw-2rem))] overflow-y-auto rounded-2xl bg-stone-50 p-0 shadow-xl backdrop:bg-stone-900/50"
    >
      <div className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-stone-200 bg-white px-5 py-3">
        <p className="truncate text-sm font-medium text-stone-700">{citation.file_name}</p>
        <button
          type="button"
          onClick={() => dialog.current?.close()}
          className="rounded-lg px-2 py-1 text-sm text-stone-500 hover:bg-stone-100 hover:text-stone-900"
          aria-label="Close"
        >
          ✕ Close
        </button>
      </div>
      <div className="p-5">
        <SlideContent materialId={citation.material_id} page={page} onPage={setPage} />
      </div>
    </dialog>
  );
}
