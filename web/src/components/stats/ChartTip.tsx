import type { ReactNode } from "react";

/** A tooltip box: the value first and strongest, then what it is. */
export function ChartTip({
  value,
  children,
}: {
  value: ReactNode;
  children?: ReactNode;
}) {
  return (
    <div className="rounded-xl bg-white px-3 py-2 text-xs shadow-[0_8px_24px_rgb(20_33_61/0.14)] ring-1 ring-stone-200">
      <p className="text-sm font-extrabold text-ink">{value}</p>
      {children && (
        <div className="mt-0.5 space-y-0.5 text-stone-600">{children}</div>
      )}
    </div>
  );
}

export const AXIS_TICK = { fill: "#5b6685", fontSize: 11 } as const;
