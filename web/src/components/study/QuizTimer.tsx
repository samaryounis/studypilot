"use client";

import { useEffect, useRef, useState } from "react";
import { countdown, isTimeLow } from "@/lib/format";
import { cn } from "@/lib/cn";
import { Button } from "@/components/ui/Button";
import { ErrorNote } from "@/components/ui/Feedback";
import { Input, Select } from "@/components/ui/Field";

type Props = {
  deadlineAt: string;
  serverTime: string;
  /** When serverTime was read: their difference corrects the device clock. */
  loadedAt: number;
  limitSec: number;
  onTimeUp: () => void;
  /** Without it (exams), no extra time is offered. */
  onAddTime?: (minutes: number) => void;
  adding?: boolean;
  addError?: unknown;
};

/** Counts down to the deadline; near the end of a quiz, offers extra time. */
export function QuizTimer(props: Props) {
  const { deadlineAt, serverTime, loadedAt, limitSec, onTimeUp } = props;
  const offset = Date.parse(serverTime) - loadedAt; // server clock minus device clock
  const deadline = Date.parse(deadlineAt);
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(id);
  }, []);

  const left = deadline - (now + offset);
  const over = left <= 0;
  const reported = useRef(false);
  useEffect(() => {
    if (over && !reported.current) {
      reported.current = true;
      onTimeUp();
    }
    if (!over) reported.current = false; // extra time was added
  }, [over, onTimeUp]);

  const low = isTimeLow(left, limitSec);
  return (
    <>
      <span
        role="timer"
        aria-label="Time left"
        className={cn(
          "rounded-md px-2 py-0.5 font-mono text-sm tabular-nums",
          left <= 60_000
            ? "bg-rose-50 text-rose-700"
            : low
              ? "bg-amber-50 text-amber-800"
              : "bg-stone-100 text-stone-700",
        )}
      >
        ⏱ {countdown(left)}
      </span>
      {low && !over && props.onAddTime && <ExtraTime {...props} />}
    </>
  );
}

function ExtraTime({ onAddTime, adding, addError }: Props) {
  const [amount, setAmount] = useState("10");
  const [unit, setUnit] = useState<"minutes" | "hours">("minutes");
  const minutes = Number(amount) * (unit === "hours" ? 60 : 1);
  const valid = Number.isInteger(minutes) && minutes >= 1 && minutes <= 24 * 60;

  return (
    // Placed under the header by the parent's flex-wrap (basis-full).
    <form
      className="basis-full rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900"
      onSubmit={(e) => {
        e.preventDefault();
        if (valid) onAddTime?.(minutes);
      }}
    >
      <p>
        Time is almost up. Need more time? It’s your practice, so you can add
        some.
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <Input
          type="number"
          min={1}
          max={unit === "hours" ? 24 : 24 * 60}
          value={amount}
          onChange={(e) => setAmount(e.target.value)}
          aria-label="Extra time"
          className="h-9 w-20"
        />
        <Select
          value={unit}
          onChange={(e) => setUnit(e.target.value as "minutes" | "hours")}
          aria-label="Unit"
          className="h-9 w-28"
        >
          <option value="minutes">minutes</option>
          <option value="hours">hours</option>
        </Select>
        <Button type="submit" size="sm" disabled={!valid || adding}>
          {adding ? "Adding…" : "Add time"}
        </Button>
      </div>
      {!valid && amount !== "" && (
        <p className="mt-1 text-xs">Choose between 1 minute and 24 hours.</p>
      )}
      <ErrorNote error={addError} />
    </form>
  );
}
