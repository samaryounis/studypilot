"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ActivityDay } from "@/lib/api/types";
import { percent, shortDay } from "@/lib/stats";
import { ChartCard, StatsTable } from "./ChartCard";
import { AXIS_TICK, ChartTip } from "./ChartTip";
import { CHART } from "./colors";

const tickDay = (date: string) =>
  new Date(`${date}T00:00:00`).toLocaleDateString("en", {
    month: "short",
    day: "numeric",
  });

/** The average score of each day's answers, joined across days without any. */
export function AccuracyChart({
  days,
  today,
}: {
  days: ActivityDay[];
  today: string;
}) {
  const answered = days.filter((d) => d.questions > 0);
  const data = days.map((d) => ({
    ...d,
    score: d.accuracy === null ? null : Math.round(d.accuracy * 100),
  }));
  const last = answered.at(-1);

  return (
    <ChartCard
      title="Accuracy per day"
      note="The average score of the questions you answered each day (a half-right answer counts half)."
      table={
        <StatsTable
          head={["Day", "Answers", "Accuracy"]}
          rows={[...answered]
            .reverse()
            .map((d) => [
              shortDay(d.date, today),
              d.questions,
              percent(d.accuracy),
            ])}
          empty="No answers in these days yet."
        />
      }
    >
      {answered.length === 0 ? (
        <p className="py-10 text-center text-sm text-stone-500">
          No answers in these days yet.
        </p>
      ) : (
        <div
          className="h-56"
          role="img"
          aria-label={`Accuracy per day on ${answered.length} days with answers${last ? `; on ${shortDay(last.date, today)} it was ${percent(last.accuracy)}` : ""}.`}
        >
          <ResponsiveContainer width="100%" height="100%">
            <LineChart
              data={data}
              margin={{ top: 18, right: 12, bottom: 0, left: 0 }}
            >
              <CartesianGrid vertical={false} stroke={CHART.grid} />
              <XAxis
                dataKey="date"
                tickFormatter={tickDay}
                tick={AXIS_TICK}
                tickLine={false}
                axisLine={{ stroke: CHART.axis }}
                interval="preserveStartEnd"
                minTickGap={20}
              />
              <YAxis
                domain={[0, 100]}
                ticks={[0, 25, 50, 75, 100]}
                tickFormatter={(v: number) => `${v}%`}
                tick={AXIS_TICK}
                tickLine={false}
                axisLine={false}
                width={48}
              />
              <Tooltip
                cursor={{ stroke: CHART.axis, strokeWidth: 1 }}
                content={({ active, payload }) => {
                  const day = active
                    ? (payload?.[0]?.payload as ActivityDay | undefined)
                    : undefined;
                  if (!day) return null;
                  return (
                    <ChartTip
                      value={
                        day.questions ? percent(day.accuracy) : "No answers"
                      }
                    >
                      <p>{shortDay(day.date, today)}</p>
                      {day.questions > 0 && <p>{day.questions} answered</p>}
                    </ChartTip>
                  );
                }}
              />
              <Line
                dataKey="score"
                stroke={CHART.mark}
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
                connectNulls
                dot={{
                  r: 4,
                  fill: CHART.mark,
                  stroke: CHART.surface,
                  strokeWidth: 2,
                }}
                activeDot={{
                  r: 5,
                  fill: CHART.mark,
                  stroke: CHART.surface,
                  strokeWidth: 2,
                }}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </ChartCard>
  );
}
