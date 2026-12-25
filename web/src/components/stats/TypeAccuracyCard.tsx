import type { TypeAccuracy } from "@/lib/api/types";
import { TYPE_NAMES, percent } from "@/lib/stats";
import { ChartCard, StatsTable } from "./ChartCard";
import { MeterList } from "./MeterList";

/** How well each kind of question goes, in the chosen days. */
export function TypeAccuracyCard({ types }: { types: TypeAccuracy[] }) {
  return (
    <ChartCard
      title="Accuracy by question type"
      note="In the days you picked."
      table={
        <StatsTable
          head={["Type", "Answers", "Accuracy"]}
          rows={types.map((t) => [
            TYPE_NAMES[t.type] ?? t.type,
            t.answered,
            percent(t.accuracy),
          ])}
          empty="No answers in these days yet."
        />
      }
    >
      {types.length === 0 ? (
        <p className="py-6 text-sm text-stone-500">
          No answers in these days yet.
        </p>
      ) : (
        <MeterList
          missing="–"
          rows={types.map((t) => ({
            key: t.type,
            name: TYPE_NAMES[t.type] ?? t.type,
            value: t.accuracy,
            detail: t.answered === 1 ? "1 answer" : `${t.answered} answers`,
          }))}
        />
      )}
    </ChartCard>
  );
}
