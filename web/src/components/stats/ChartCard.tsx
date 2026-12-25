"use client";

import { useId, useState, type ReactNode } from "react";
import { Card, CardTitle } from "@/components/ui/Card";

/**
 * A chart in a card, with a "Table" button that shows the same numbers as a
 * table (for screen readers, and for reading exact values).
 */
export function ChartCard({
  title,
  note,
  table,
  children,
}: {
  title: string;
  note?: ReactNode;
  table?: ReactNode;
  children: ReactNode;
}) {
  const [asTable, setAsTable] = useState(false);
  const id = useId();
  return (
    <Card className="min-w-0">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <CardTitle>{title}</CardTitle>
          {note && <p className="mt-0.5 text-xs text-stone-500">{note}</p>}
        </div>
        {table && (
          <button
            type="button"
            onClick={() => setAsTable((t) => !t)}
            aria-expanded={asTable}
            aria-controls={id}
            className="shrink-0 rounded-[10px] px-2.5 py-1 text-xs font-semibold text-stone-600 ring-1 ring-stone-200 hover:bg-stone-50 hover:text-ink"
          >
            {asTable ? "Chart" : "Table"}
          </button>
        )}
      </div>
      <div id={id} className="mt-4">
        {asTable && table ? table : children}
      </div>
    </Card>
  );
}

/** A small table of numbers: the chart's twin. */
export function StatsTable({
  head,
  rows,
  empty = "Nothing here yet.",
}: {
  head: string[];
  rows: (string | number)[][];
  empty?: string;
}) {
  if (!rows.length) return <p className="text-sm text-stone-500">{empty}</p>;
  return (
    <div className="max-h-80 overflow-auto">
      <table className="w-full text-left text-sm">
        <thead className="sticky top-0 bg-white text-xs text-stone-500">
          <tr>
            {head.map((h, i) => (
              <th
                key={h}
                className={
                  i
                    ? "px-2 py-1.5 text-end font-semibold"
                    : "py-1.5 font-semibold"
                }
              >
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="tabular-nums">
          {rows.map((row) => (
            <tr key={String(row[0])} className="border-t border-stone-100">
              {row.map((cell, i) => (
                <td
                  key={i}
                  className={i ? "px-2 py-1.5 text-end" : "py-1.5 text-ink"}
                >
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
