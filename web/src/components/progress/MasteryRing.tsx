const R = 31;
const CIRCUMFERENCE = 2 * Math.PI * R;

/**
 * A ring that fills with the mastery percentage. `value` is 0-1, or null
 * before the first answer (an empty ring with a dash).
 */
export function MasteryRing({
  value,
  size = 76,
  track = "#2A3858",
  text = "#FFFFFF",
}: {
  value: number | null;
  size?: number;
  track?: string;
  text?: string;
}) {
  const pct = value === null ? null : Math.round(value * 100);
  const filled = pct === null ? 0 : (pct / 100) * CIRCUMFERENCE;
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 76 76"
      role="img"
      aria-label={pct === null ? "No mastery yet" : `Mastery ${pct}%`}
      className="shrink-0"
    >
      <circle cx="38" cy="38" r={R} fill="none" stroke={track} strokeWidth="9" />
      {filled > 0 && (
        <circle
          cx="38"
          cy="38"
          r={R}
          fill="none"
          stroke="var(--color-sun)"
          strokeWidth="9"
          strokeLinecap="round"
          strokeDasharray={`${filled} ${CIRCUMFERENCE}`}
          transform="rotate(-90 38 38)"
          className="transition-[stroke-dasharray] duration-700"
        />
      )}
      <text
        x="38"
        y="43.5"
        textAnchor="middle"
        fontSize="16"
        fontWeight="800"
        fill={text}
        fontFamily="inherit"
      >
        {pct === null ? "–" : `${pct}%`}
      </text>
    </svg>
  );
}

/** "Up 12% this week." and friends, for the course card. */
export function weekLine(change: number | null, answered: number): string {
  if (answered === 0) return "Take a quiz to see it grow.";
  if (change === null) return `From ${answered} question${answered === 1 ? "" : "s"} so far.`;
  const points = Math.round(change * 100);
  if (points > 0) return `Up ${points}% this week.`;
  if (points < 0) return `Down ${-points}% this week.`;
  return "Same as last week.";
}
