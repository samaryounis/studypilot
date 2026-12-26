import type { StudySection } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { slidesLabel } from "@/lib/study";

const pct = (value: number) => `${Math.round(value * 100)}%`;

/** The path, one row per section: done (with its quiz score), the one she
 * is on, and the ones still ahead. */
export function SectionChecklist({
  sections,
  currentId,
}: {
  sections: StudySection[];
  currentId: string | null;
}) {
  const manyFiles = new Set(sections.map((s) => s.file_name)).size > 1;
  return (
    <ol className="space-y-1" aria-label="Sections">
      {sections.map((section) => {
        const current = section.id === currentId;
        const done = section.status === "completed";
        return (
          <li
            key={section.id}
            aria-current={current ? "step" : undefined}
            className={cn(
              "flex items-start gap-2.5 rounded-xl px-2.5 py-2",
              current && "bg-brand-50 ring-1 ring-brand-200",
            )}
          >
            <span
              aria-hidden
              className={cn(
                "mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full text-xs font-extrabold",
                done && "bg-emerald-500 text-white",
                current && "bg-brand-600 text-white",
                !done &&
                  !current &&
                  "bg-white text-stone-500 ring-1 ring-stone-300",
              )}
            >
              {done ? "✓" : section.position}
            </span>
            <div className="min-w-0 flex-1">
              <p
                dir="auto"
                className={cn(
                  "text-sm font-semibold leading-snug",
                  done ? "text-stone-500" : "text-ink",
                )}
              >
                {section.title}
              </p>
              <p className="text-xs text-stone-500">
                {manyFiles && `${section.file_name} · `}
                {slidesLabel(section)}
                <span className="sr-only">
                  {done ? ", done" : current ? ", you are here" : ""}
                </span>
              </p>
            </div>
            {done && section.score !== null && (
              <span className="mt-0.5 text-xs font-bold text-stone-600">
                {pct(section.score)}
              </span>
            )}
          </li>
        );
      })}
    </ol>
  );
}
