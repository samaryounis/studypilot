import { cn } from "@/lib/cn";

const TONES = {
  neutral: "bg-stone-100 text-stone-700",
  busy: "bg-amber-50 text-amber-800",
  good: "bg-emerald-50 text-emerald-800",
  partial: "bg-amber-50 text-amber-800",
  bad: "bg-rose-50 text-rose-800",
} as const;

export type Tone = keyof typeof TONES;

export function Badge({ tone = "neutral", children }: { tone?: Tone; children: React.ReactNode }) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium",
        TONES[tone],
      )}
    >
      {children}
    </span>
  );
}
