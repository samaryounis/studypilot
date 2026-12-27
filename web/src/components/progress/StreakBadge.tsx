"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useStreak } from "@/hooks/useProgress";
import { cn } from "@/lib/cn";
import { todayHint } from "@/lib/stats";
import { FlameIcon } from "./FlameIcon";

const DAY = new Intl.DateTimeFormat("en", {
  weekday: "narrow",
  timeZone: "UTC",
});

/**
 * "4-day streak" in the header (just "4" below tablet width). A day counts
 * when you finish a quiz or mock exam, review 10 cards, or study for 10
 * minutes (spec §5.6). Opens to show the last seven days, what is left today,
 * and a link to the stats page.
 */
export function StreakBadge() {
  const streak = useStreak();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (
        e instanceof KeyboardEvent
          ? e.key === "Escape"
          : !box.current?.contains(e.target as Node)
      )
        setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);

  if (!streak.data) return null;
  const { current, longest, today_done, today, week } = streak.data;
  const active = week.filter((d) => d.active).length;
  const label = current > 0 ? `${current}-day streak` : "Start a streak";

  return (
    <div ref={box} className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-label={label}
        className={cn(
          "flex items-center gap-1.5 rounded-full px-3 py-[7px] text-[13px] font-bold transition-colors",
          current > 0
            ? "bg-brand-100 text-brand-800 hover:bg-brand-200"
            : "bg-stone-100 text-stone-600 hover:bg-stone-200",
        )}
      >
        <FlameIcon />
        {/* Just the number on a narrow screen, so the header's top row fits. */}
        <span className="md:hidden">{current}</span>
        <span className="hidden md:inline">{label}</span>
      </button>
      {open && (
        <div className="absolute end-0 top-full z-30 mt-2 w-64 rounded-[18px] bg-white p-4 shadow-[0_12px_40px_rgb(20_33_61/0.16)] ring-1 ring-stone-200">
          <p className="text-sm font-extrabold">This week</p>
          <p className="mt-0.5 text-xs text-stone-500">
            Study days: {active} of the last 7. Longest streak: {longest}{" "}
            {longest === 1 ? "day" : "days"}.
          </p>
          <ol className="mt-3 flex justify-between">
            {week.map((d) => (
              <li key={d.date} className="flex flex-col items-center gap-1">
                <span
                  className={cn(
                    "grid size-7 place-items-center rounded-full",
                    d.active
                      ? "bg-brand-500 text-white"
                      : "bg-stone-100 text-stone-400",
                  )}
                  title={d.date}
                >
                  {d.active ? <FlameIcon size={13} /> : null}
                </span>
                <span className="text-[11px] font-semibold text-stone-500">
                  {DAY.format(new Date(`${d.date}T00:00:00Z`))}
                </span>
              </li>
            ))}
          </ol>
          <p className="mt-3 rounded-xl bg-stone-50 px-3 py-2 text-xs text-stone-600">
            {todayHint(today, today_done, current)}
          </p>
          <Link
            href="/stats"
            onClick={() => setOpen(false)}
            className="mt-3 block text-center text-sm font-bold text-brand-700 hover:text-brand-800"
          >
            See all your stats →
          </Link>
        </div>
      )}
    </div>
  );
}
