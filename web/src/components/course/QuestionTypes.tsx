"use client";

import { Input } from "@/components/ui/Field";

export type ChoiceType = "mcq" | "true_false" | "multi";
export type TypeCounts = Record<ChoiceType, number>;

const TYPES: {
  type: ChoiceType;
  title: string;
  hint: string;
  tone: string;
  icon: React.ReactNode;
}[] = [
  {
    type: "mcq",
    title: "Multiple choice",
    hint: "Pick the one right answer from four",
    tone: "bg-emerald-50 text-emerald-700",
    icon: (
      <path d="M4 6.5l1.2 1.2L7.5 5.5M4 12l1.2 1.2L7.5 11M4 17.5l1.2 1.2 2.3-2.2M11 6.5h9M11 12h9M11 17.5h9" />
    ),
  },
  {
    type: "true_false",
    title: "True or false",
    hint: "Decide if a statement is true or false",
    tone: "bg-violet-50 text-violet-700",
    icon: (
      <>
        <rect x="4" y="4" width="16" height="16" rx="3" />
        <path d="M8.5 12.2l2.4 2.4 4.6-5" />
      </>
    ),
  },
  {
    type: "multi",
    title: "Multiple answers",
    hint: "More than one answer is right: pick them all",
    tone: "bg-sky-50 text-sky-700",
    icon: (
      <>
        <rect x="3.5" y="3.5" width="7" height="7" rx="1.8" />
        <rect x="13.5" y="13.5" width="7" height="7" rx="1.8" />
        <path d="M5.3 7.1l1.3 1.3 2.3-2.4M15.3 17.1l1.3 1.3 2.3-2.4M13.5 7h7M3.5 17h7" />
      </>
    ),
  },
];

export const total = (counts: TypeCounts) =>
  counts.mcq + counts.true_false + counts.multi;

/** How many questions of each type: a row per type with − and + buttons. */
export function QuestionTypes({
  counts,
  max,
  onChange,
}: {
  counts: TypeCounts;
  /** The most questions a quiz can have, all types together. */
  max: number;
  onChange: (counts: TypeCounts) => void;
}) {
  const room = max - total(counts);
  const set = (type: ChoiceType, value: number) =>
    onChange({
      ...counts,
      [type]: Math.max(0, Math.min(value, counts[type] + room)),
    });

  return (
    <fieldset>
      <legend className="mb-1 text-xs font-medium text-stone-600">
        Questions
      </legend>
      <div className="divide-y divide-stone-100 rounded-[18px] border border-stone-200">
        {TYPES.map(({ type, title, hint, tone, icon }) => (
          <div key={type} className="flex items-center gap-3 px-3 py-3 sm:px-4">
            <span
              aria-hidden="true"
              className={`grid size-10 shrink-0 place-items-center rounded-[12px] ${tone}`}
            >
              <svg
                viewBox="0 0 24 24"
                className="size-5"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                {icon}
              </svg>
            </span>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-bold">{title}</p>
              <p className="text-xs text-stone-500">{hint}</p>
            </div>
            <div className="flex shrink-0 items-center gap-1">
              <StepButton
                label={`Fewer ${title.toLowerCase()} questions`}
                onClick={() => set(type, counts[type] - 1)}
                disabled={counts[type] === 0}
              >
                −
              </StepButton>
              <Input
                type="number"
                inputMode="numeric"
                min={0}
                max={counts[type] + room}
                aria-label={`${title} questions`}
                value={counts[type]}
                onChange={(e) => set(type, Number(e.target.value) || 0)}
                onFocus={(e) => e.target.select()}
                className="h-10 w-12 px-0 text-center font-semibold [appearance:textfield] [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none"
              />
              <StepButton
                label={`More ${title.toLowerCase()} questions`}
                onClick={() => set(type, counts[type] + 1)}
                disabled={room === 0}
              >
                +
              </StepButton>
            </div>
          </div>
        ))}
      </div>
      <p className="mt-1 text-xs text-stone-500">
        {total(counts) === 0
          ? "Add at least one question."
          : `${total(counts)} question${total(counts) === 1 ? "" : "s"} in total (up to ${max}).`}
      </p>
    </fieldset>
  );
}

function StepButton({
  label,
  onClick,
  disabled,
  children,
}: {
  label: string;
  onClick: () => void;
  disabled: boolean;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      onClick={onClick}
      disabled={disabled}
      className="grid size-8 place-items-center rounded-full text-lg leading-none text-stone-600 hover:bg-stone-100 disabled:text-stone-300 disabled:hover:bg-transparent"
    >
      {children}
    </button>
  );
}
