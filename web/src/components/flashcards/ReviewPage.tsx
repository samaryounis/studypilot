"use client";

import { useState } from "react";
import { useReviewCount } from "@/hooks/useReview";
import { cn } from "@/lib/cn";
import { MyCards } from "./MyCards";
import { ReviewSession } from "./ReviewSession";

/** Spaced repetition: today's review, and the student's cards. */
export function ReviewPage() {
  const [tab, setTab] = useState<"today" | "cards">("today");
  const count = useReviewCount();
  const tabClass = (on: boolean) =>
    cn(
      "rounded-[10px] px-4 py-1.5 text-sm font-semibold",
      on ? "bg-white text-ink shadow-sm" : "text-stone-600 hover:text-ink",
    );

  return (
    <div className="mx-auto w-full max-w-2xl space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink">Review</h1>
        <p className="text-sm text-stone-600">
          Cards and missed quiz questions come back just before you would forget
          them.
        </p>
      </div>
      <div className="inline-flex rounded-xl bg-stone-100 p-1" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "today"}
          onClick={() => setTab("today")}
          className={tabClass(tab === "today")}
        >
          Today{count.data ? ` (${count.data.due})` : ""}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "cards"}
          onClick={() => setTab("cards")}
          className={tabClass(tab === "cards")}
        >
          My cards
        </button>
      </div>
      {tab === "today" ? <ReviewSession /> : <MyCards />}
    </div>
  );
}
