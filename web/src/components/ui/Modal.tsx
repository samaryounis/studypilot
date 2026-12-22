"use client";

import { useEffect, useRef } from "react";

/** A window over the page. Closes on Escape, on a click outside, or with ✕. */
export function Modal({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: React.ReactNode;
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
      aria-label={title}
      className="m-auto max-h-[90dvh] w-[min(32rem,calc(100vw-2rem))] overflow-y-auto rounded-2xl bg-white p-0 shadow-xl backdrop:bg-stone-900/50"
    >
      <div className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-stone-100 bg-white px-5 py-3">
        <p className="min-w-0 truncate font-extrabold text-ink">{title}</p>
        <button
          type="button"
          onClick={() => dialog.current?.close()}
          className="rounded-lg px-2 py-1 text-sm text-stone-500 hover:bg-stone-100"
        >
          ✕ Close
        </button>
      </div>
      <div className="p-5">{children}</div>
    </dialog>
  );
}
