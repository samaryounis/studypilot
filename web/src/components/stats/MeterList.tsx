import { CHART } from "./colors";
import { percent } from "@/lib/stats";

export type MeterRow = {
  key: string;
  name: string;
  value: number | null; // 0-1; null: nothing to show yet
  detail: string; // "120 answers"
};

/** One bar per row against its own whole (100%), names and figures beside. */
export function MeterList({
  rows,
  missing,
}: {
  rows: MeterRow[];
  missing: string;
}) {
  return (
    <ul className="space-y-3">
      {rows.map((row) => (
        <li
          key={row.key}
          className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1 sm:grid-cols-[minmax(0,14rem)_minmax(0,1fr)_auto]"
        >
          <span
            className="truncate text-sm font-semibold text-ink"
            title={row.name}
          >
            {row.name}
          </span>
          <span className="text-end text-sm font-bold text-ink sm:order-last">
            {row.value === null ? (
              <span className="font-medium text-stone-500">{missing}</span>
            ) : (
              percent(row.value)
            )}
          </span>
          <span className="col-span-2 flex items-center gap-2 sm:col-span-1">
            <span
              className="h-2 flex-1 overflow-hidden rounded-full"
              style={{ background: CHART.track }}
              role="img"
              aria-label={`${row.name}: ${row.value === null ? missing : percent(row.value)}, ${row.detail}`}
            >
              <span
                className="block h-full rounded-full"
                style={{
                  width: `${Math.round((row.value ?? 0) * 100)}%`,
                  background: CHART.mark,
                }}
              />
            </span>
            <span className="w-24 shrink-0 text-xs text-stone-500">
              {row.detail}
            </span>
          </span>
        </li>
      ))}
    </ul>
  );
}
