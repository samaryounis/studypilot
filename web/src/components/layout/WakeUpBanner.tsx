"use client";

import { useUiStore } from "@/stores/uiStore";
import { Spinner } from "@/components/ui/Feedback";

/** Shown while a request is slow (the free server waking up, or a long AI call). */
export function WakeUpBanner() {
  const waking = useUiStore((s) => s.waking);
  if (!waking) return null;
  return (
    <div role="status" className="flex shrink-0 items-center justify-center gap-2 bg-amber-50 px-4 py-2 text-sm text-amber-900">
      <Spinner className="size-3" />
      Still working… If StudyPilot was idle, the server takes up to a minute to wake up.
    </div>
  );
}
