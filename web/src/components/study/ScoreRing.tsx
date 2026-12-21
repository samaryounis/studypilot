const R = 64;
const CIRCUMFERENCE = 2 * Math.PI * R;

/** Red, amber or green by how the quiz went. */
export function scoreTone(fraction: number): { color: string; message: string } {
  if (fraction >= 0.8) return { color: "#12A37F", message: "Great job!" };
  if (fraction >= 0.5) return { color: "#F29A00", message: "Good effort!" };
  return { color: "#E5432A", message: "Keep practicing!" };
}

/** The quiz score as a ring, with the percentage inside. `value` is 0-1. */
export function ScoreRing({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  const { color } = scoreTone(value);
  const filled = (pct / 100) * CIRCUMFERENCE;
  return (
    <svg width="168" height="168" viewBox="0 0 160 160" role="img" aria-label={`Score ${pct}%`}>
      <circle cx="80" cy="80" r={R} fill="none" stroke="var(--color-stone-100)" strokeWidth="12" />
      {filled > 0 && (
        <circle
          cx="80"
          cy="80"
          r={R}
          fill="none"
          stroke={color}
          strokeWidth="12"
          strokeLinecap="round"
          strokeDasharray={`${filled} ${CIRCUMFERENCE}`}
          transform="rotate(-90 80 80)"
        />
      )}
      <text
        x="80"
        y="92"
        textAnchor="middle"
        fontSize="36"
        fontWeight="800"
        fill={color}
        fontFamily="inherit"
      >
        {pct}%
      </text>
    </svg>
  );
}
