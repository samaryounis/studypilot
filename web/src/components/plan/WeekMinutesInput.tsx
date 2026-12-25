"use client";

import { cn } from "@/lib/cn";
import {
  duration,
  MAX_DAY_MINUTES,
  readWeek,
  WEEKDAY_NAMES,
  WEEKDAYS,
  weekTotal,
  type WeekDraft,
} from "@/lib/plans";
import { Input } from "@/components/ui/Field";

/** Seven small boxes, Saturday to Friday: the minutes she can study on each
 * day of the week. */
export function WeekMinutesInput({
  value,
  onChange,
}: {
  value: WeekDraft;
  onChange: (week: WeekDraft) => void;
}) {
  const week = readWeek(value);
  const problem = typeof week === "string" ? week : null;
  return (
    <fieldset>
      <legend className="mb-1 text-xs font-semibold text-stone-600">
        Minutes you can study each day
      </legend>
      <div className="grid grid-cols-4 gap-2 sm:grid-cols-7">
        {WEEKDAYS.map((day) => (
          <label key={day} className="block">
            <span className="block text-center text-xs font-bold text-stone-500">
              {WEEKDAY_NAMES[day]}
            </span>
            <Input
              type="number"
              inputMode="numeric"
              min={0}
              max={MAX_DAY_MINUTES}
              step={5}
              value={value[day]}
              onChange={(e) => onChange({ ...value, [day]: e.target.value })}
              className="mt-1 px-1 text-center"
            />
          </label>
        ))}
      </div>
      <p
        className={cn(
          "mt-1 text-xs",
          problem ? "text-amber-800" : "text-stone-500",
        )}
      >
        {problem ??
          `${duration(weekTotal(week as Exclude<typeof week, string>))} a week. Put 0 on days you can't study.`}
      </p>
    </fieldset>
  );
}
