import Link from "next/link";
import type { ChatAction } from "@/lib/api/types";
import { buttonStyles } from "@/components/ui/Button";

/** Under a chat reply about a study session: the way into it. */
export function StudyAction({ actions }: { actions: ChatAction[] }) {
  const session = actions.find((a) => a.kind === "study");
  if (!session) return null;
  return (
    <div className="mt-3 border-t border-stone-200 pt-3">
      <Link
        href={`/study/${session.id}`}
        className={buttonStyles({ size: "sm" })}
      >
        {session.title} →
      </Link>
    </div>
  );
}
