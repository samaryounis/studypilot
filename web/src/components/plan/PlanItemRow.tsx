"use client";

import Link from "next/link";
import { useState } from "react";
import { useUpdatePlanItem } from "@/hooks/usePlan";
import type { PlanItem } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { duration, itemLinks, itemTitle, kindLabel } from "@/lib/plans";
import { Button } from "@/components/ui/Button";
import { ErrorNote } from "@/components/ui/Feedback";
import { Input } from "@/components/ui/Field";

const KIND_TONE: Record<PlanItem["type"], string> = {
  learn: "text-ink",
  review: "text-emerald-700",
  mock_exam: "text-amber-800",
};

/** One item: a tick box, what to do and for how long, and links to do it.
 * "Move" puts it on another day, up to the day before the exam. */
export function PlanItemRow({
  courseId,
  item,
  today,
  lastDay,
  canMove = true,
}: {
  courseId: string;
  item: PlanItem;
  today: string;
  lastDay: string; // the day before the exam
  canMove?: boolean;
}) {
  const update = useUpdatePlanItem(courseId);
  const [moveTo, setMoveTo] = useState<string | null>(null); // the date picked, while moving
  // The tick shows the moment it's clicked, until the server has answered.
  const [ticking, setTicking] = useState<boolean | null>(null);
  const done = ticking ?? item.done;
  const title = itemTitle(item);
  const missed = !done && item.date < today;
  const movable = canMove && !done && today <= lastDay;

  return (
    <li className={cn("flex items-start gap-3 py-2.5", done && "opacity-70")}>
      <input
        type="checkbox"
        checked={done}
        onChange={(e) => {
          const next = e.target.checked;
          setTicking(next);
          update.mutate(
            { id: item.id, done: next },
            { onSettled: () => setTicking(null) },
          );
        }}
        aria-label={`Done: ${title}`}
        className="mt-0.5 size-5 shrink-0 accent-emerald-600"
      />
      <div className="min-w-0 flex-1">
        <span
          className={cn(
            "block break-words font-semibold text-ink",
            done && "text-stone-500 line-through",
          )}
          dir="auto"
        >
          {title}
        </span>
        <span className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
          <span className={cn("font-bold", KIND_TONE[item.type])}>
            {kindLabel(item)}
          </span>
          <span className="text-stone-500">{duration(item.minutes)}</span>
          {missed && <span className="font-bold text-red-700">Missed</span>}
          {itemLinks(courseId, item).map((link) => (
            <Link
              key={link.label}
              href={link.href}
              className="font-bold text-brand-700 hover:underline"
            >
              {link.label}
            </Link>
          ))}
          {movable && (
            <button
              type="button"
              onClick={() =>
                setMoveTo((open) =>
                  open === null
                    ? item.date < today
                      ? today
                      : item.date
                    : null,
                )
              }
              aria-expanded={moveTo !== null}
              className="font-semibold text-stone-500 hover:text-ink"
            >
              Move
            </button>
          )}
        </span>
        {moveTo !== null && movable && (
          <form
            className="mt-2 flex flex-wrap items-center gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              update.mutate(
                { id: item.id, date: moveTo },
                { onSuccess: () => setMoveTo(null) },
              );
            }}
          >
            <Input
              type="date"
              min={today}
              max={lastDay}
              value={moveTo}
              onChange={(e) => setMoveTo(e.target.value)}
              aria-label={`New day for ${title}`}
              className="h-9 w-auto"
            />
            <Button
              type="submit"
              size="sm"
              disabled={
                update.isPending ||
                !moveTo ||
                moveTo < today ||
                moveTo > lastDay
              }
            >
              Move
            </Button>
          </form>
        )}
        <div className={cn(update.error ? "mt-2" : "hidden")}>
          <ErrorNote error={update.error} />
        </div>
      </div>
    </li>
  );
}
