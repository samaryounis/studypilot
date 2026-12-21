/** The tilted coral tile with the paper plane, and the name. */
export function Logo() {
  return (
    <span className="flex items-center gap-2.5">
      <span className="grid size-[34px] -rotate-6 place-items-center rounded-[11px] bg-brand-500">
        <svg
          width="18"
          height="18"
          viewBox="0 0 24 24"
          fill="none"
          stroke="#fff"
          strokeWidth="2.4"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M3 11l18-8-8 18-2-8-8-2z" />
        </svg>
      </span>
      <span className="text-[19px] font-extrabold tracking-[-0.02em] text-ink">StudyPilot</span>
    </span>
  );
}
