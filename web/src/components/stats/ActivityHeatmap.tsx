"use client";

import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
} from "react";
import type { ActivityDay } from "@/lib/api/types";
import { WEEKDAYS, WEEKDAY_NAMES } from "@/lib/plans";
import {
  dayLevel,
  daySummary,
  heatmapWeeks,
  monthLabels,
  shortDay,
  type DayLevel,
} from "@/lib/stats";
import { CHART } from "./colors";

const FILL: Record<DayLevel, string> = {
  0: CHART.empty,
  1: CHART.some,
  2: CHART.mark,
};
const LEVEL_NAME: Record<DayLevel, string> = {
  0: "Nothing",
  1: "Some study",
  2: "Study day",
};
// A day's square: 13 px on phones, 18 px from large screens; 3 px apart.
const CELL = "var(--cell)";
const ROW_LABELS = new Set([0, 2, 4, 6]); // Sat, Mon, Wed, Fri

/**
 * The last 26 weeks, one square per day, Saturday to Friday down each
 * column. A study day (it counted for the streak) is full coral; a day with
 * some study, light coral. Hover, focus or tap a day for what it held.
 */
export function ActivityHeatmap({
  days,
  today,
}: {
  days: ActivityDay[];
  today: string;
}) {
  const weeks = useMemo(() => heatmapWeeks(today), [today]);
  const months = useMemo(() => monthLabels(weeks), [weeks]);
  const byDate = useMemo(() => new Map(days.map((d) => [d.date, d])), [days]);
  const [active, setActive] = useState<string | null>(null);
  const [focus, setFocus] = useState(today);
  const scroller = useRef<HTMLDivElement>(null);
  const cells = useRef(new Map<string, HTMLButtonElement>());

  useEffect(() => {
    // On a phone, show the latest weeks first.
    const box = scroller.current;
    if (box) box.scrollLeft = box.scrollWidth;
  }, []);

  const label = (date: string) => {
    const day = byDate.get(date);
    const level = dayLevel(day);
    return `${shortDay(date, today)}: ${LEVEL_NAME[level]}${day && level ? ` · ${daySummary(day)}` : ""}`;
  };

  const move = (e: KeyboardEvent, date: string) => {
    const step = { ArrowUp: -1, ArrowDown: 1, ArrowLeft: -7, ArrowRight: 7 }[
      e.key
    ];
    if (!step) return;
    e.preventDefault();
    const flat = weeks.flat();
    const next = flat[flat.indexOf(date) + step];
    if (!next) return;
    setFocus(next);
    cells.current.get(next)?.focus();
  };

  const shown = active ? byDate.get(active) : undefined;
  return (
    <div>
      <div ref={scroller} className="overflow-x-auto pb-1">
        <div className="inline-grid grid-cols-[auto_1fr] gap-x-2 [--cell:13px] lg:[--cell:18px]">
          <span className="sticky start-0 z-10 bg-white" />
          <div
            className="flex gap-[3px] text-[11px] text-stone-500"
            aria-hidden="true"
          >
            {months.map((m, i) => (
              <span key={i} className="relative h-4" style={{ width: CELL }}>
                {m && (
                  <span className="absolute start-0 top-0 whitespace-nowrap">
                    {m}
                  </span>
                )}
              </span>
            ))}
          </div>
          <div
            className="sticky start-0 z-10 grid grid-rows-[repeat(7,var(--cell))] items-center gap-[3px] bg-white pe-1 text-[11px] leading-none text-stone-500"
            aria-hidden="true"
          >
            {WEEKDAYS.map((d, i) => (
              <span key={d}>
                {ROW_LABELS.has(i) ? WEEKDAY_NAMES[d].slice(0, 3) : ""}
              </span>
            ))}
          </div>
          <div
            role="group"
            aria-label="Study days in the last 26 weeks. Use the arrow keys to move between days."
            className="flex gap-[3px]"
            onMouseLeave={() => setActive(null)}
          >
            {weeks.map((week, w) => (
              <div key={w} className="grid grid-rows-7 gap-[3px]">
                {week.map((date, d) =>
                  date ? (
                    <button
                      key={date}
                      ref={(el) => {
                        if (el) cells.current.set(date, el);
                        else cells.current.delete(date);
                      }}
                      type="button"
                      tabIndex={date === focus ? 0 : -1}
                      aria-label={label(date)}
                      onMouseEnter={() => setActive(date)}
                      onFocus={() => {
                        setActive(date);
                        setFocus(date);
                      }}
                      onBlur={() => setActive(null)}
                      onClick={() => setActive(date)}
                      onKeyDown={(e) => move(e, date)}
                      className="rounded-[3px] outline-offset-1 hover:ring-2 hover:ring-ink/25 focus-visible:outline-2 focus-visible:outline-ink"
                      style={{
                        width: CELL,
                        height: CELL,
                        background: FILL[dayLevel(byDate.get(date))],
                      }}
                    />
                  ) : (
                    <span
                      key={`${w}-${d}`}
                      style={{ width: CELL, height: CELL }}
                    />
                  ),
                )}
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="mt-3 flex min-h-10 flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <p className="text-sm text-ink" aria-live="polite">
          {active ? (
            <>
              <span className="font-bold">{shortDay(active, today)}</span>
              <span className="text-stone-600">
                {" "}
                · {LEVEL_NAME[dayLevel(shown)]}
                {shown && dayLevel(shown) > 0 ? ` · ${daySummary(shown)}` : ""}
              </span>
            </>
          ) : (
            <span className="text-stone-500">
              Point at a day to see what you did.
            </span>
          )}
        </p>
        <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-stone-600">
          {([0, 1, 2] as DayLevel[]).map((level) => (
            <li key={level} className="flex items-center gap-1.5">
              <span
                className="size-3 rounded-[3px]"
                style={{ background: FILL[level] }}
              />
              {level === 2
                ? "Study day (counts for your streak)"
                : LEVEL_NAME[level]}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
