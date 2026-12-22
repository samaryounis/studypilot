import Link from "next/link";

/** "Group" in the header: the class group chat summary, for every course. */
export function GroupButton() {
  return (
    <Link
      href="/group"
      className="flex items-center gap-1.5 rounded-full bg-stone-100 px-3 py-1.5 text-sm font-bold text-stone-700 hover:bg-stone-200"
      aria-label="Group chat"
    >
      <span aria-hidden>💬</span>
      <span className="hidden sm:inline">Group</span>
    </Link>
  );
}
