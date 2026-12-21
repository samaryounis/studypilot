"use client";

import Link from "next/link";
import { useReviewCount } from "@/hooks/useReview";

/** "Review" in the header, with how many items are due today. */
export function ReviewButton() {
  const count = useReviewCount();
  const due = count.data?.due ?? 0;
  return (
    <Link
      href="/review"
      className="flex items-center gap-1.5 rounded-full bg-brand-50 px-3 py-1.5 text-sm font-bold text-brand-800 hover:bg-brand-100"
      aria-label={due ? `Review, ${due} due today` : "Review"}
    >
      <span aria-hidden>🃏</span>
      <span className="hidden sm:inline">Review</span>
      {due > 0 && (
        <span className="min-w-5 rounded-full bg-brand-600 px-1.5 text-center text-xs text-white">
          {due > 99 ? "99+" : due}
        </span>
      )}
    </Link>
  );
}
