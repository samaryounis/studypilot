"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ActivityDay } from "@/lib/api/types";
import { duration, longDay } from "@/lib/plans";
import { shortDay } from "@/lib/stats";
import { ChartCard, StatsTable } from "./ChartCard";
import { AXIS_TICK, ChartTip } from "./ChartTip";
import { CHART } from "./colors";

const tickDay = (date: string) =>
  new Date(`${date}T00:00:00`).toLocaleDateString("en", {
    month: "short",
    day: "numeric",
  });

/** Active study minutes per day, with the daily goal as a dashed line. */
export function MinutesChart({
  days,
  goal,
  timedFrom,
  today,
}: {
  days: ActivityDay[];
  goal: number;
  timedFrom: string | null;
  today: string;
}) {
  const timed = days.filter((d) => d.minutes !== null);
  const total = timed.reduce((sum, d) => sum + (d.minutes ?? 0), 0);
  const most = Math.max(0, ...timed.map((d) => d.minutes ?? 0));
  const note =
    timedFrom === null
      ? "Time counts while you read slides, take quizzes and mock exams, review cards or ask the tutor."
      : timedFrom > days[0]?.date
        ? `Minutes of active study each day, counted since ${longDay(timedFrom)}.`
        : "Minutes of active study each day.";

  return (
    <ChartCard
      title="Study time per day"
      note={note}
      table={
        <StatsTable
          head={["Day", "Study time"]}
          rows={timed
            .filter((d) => d.minutes)
            .reverse()
            .map((d) => [shortDay(d.date, today), duration(d.minutes ?? 0)])}
          empty="No study time in these days yet."
        />
      }
    >
      {total === 0 ? (
        <p className="py-10 text-center text-sm text-stone-500">
          No study time in these days yet.
        </p>
      ) : (
        <div
          className="h-56"
          role="img"
          aria-label={`Study time per day: ${duration(total)} in all, at most ${duration(most)} in a day.`}
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={days}
              margin={{ top: 18, right: 4, bottom: 0, left: 0 }}
              barCategoryGap={2}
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
                tick={AXIS_TICK}
                tickLine={false}
                axisLine={false}
                allowDecimals={false}
                domain={[0, (max: number) => Math.max(max, goal)]}
                width={44}
              />
              <Tooltip
                cursor={{ fill: "#f6f7fb" }}
                content={({ active, payload }) => {
                  const day = active
                    ? (payload?.[0]?.payload as ActivityDay | undefined)
                    : undefined;
                  if (!day) return null;
                  return (
                    <ChartTip
                      value={
                        day.minutes === null
                          ? "Not timed yet"
                          : duration(day.minutes)
                      }
                    >
                      <p>{shortDay(day.date, today)}</p>
                      {day.qualifying && <p>Study day</p>}
                    </ChartTip>
                  );
                }}
              />
              {goal > 0 && (
                <ReferenceLine
                  y={goal}
                  stroke={CHART.text}
                  strokeWidth={1.5}
                  strokeDasharray="6 4"
                  label={(props: { viewBox?: unknown }) => (
                    <GoalLabel
                      viewBox={props.viewBox}
                      text={`Daily goal ${duration(goal)}`}
                    />
                  )}
                />
              )}
              <Bar
                dataKey="minutes"
                fill={CHART.mark}
                radius={[4, 4, 0, 0]}
                maxBarSize={24}
                isAnimationActive={false}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </ChartCard>
  );
}

/** The goal line's name, above its right end, with a white halo so it stays
 * readable where a bar passes behind it. */
function GoalLabel({ viewBox, text }: { viewBox?: unknown; text: string }) {
  const box = viewBox as { x?: number; y?: number; width?: number } | undefined;
  if (box?.x === undefined || box.y === undefined || box.width === undefined)
    return null;
  return (
    <text
      x={box.x + box.width - 4}
      y={box.y - 6}
      textAnchor="end"
      fontSize={11}
      fill={CHART.text}
      stroke={CHART.surface}
      strokeWidth={4}
      strokeLinejoin="round"
      paintOrder="stroke"
    >
      {text}
    </text>
  );
}
