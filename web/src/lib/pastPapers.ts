import type { PaperSlot, PastPaper } from "@/lib/api/types";

/** Reading the paper or writing its questions: the AI is at work. */
export const isPaperBusy = (p: PastPaper) =>
  p.busy || p.status === "reading" || p.status === "writing";

/** An old exam question: a question like it is ready; its idea isn't in the
 * course's files; or none could be written yet (tried again later). */
export type SlotState = "ready" | "missing" | "unwritten";

export const slotState = (s: PaperSlot): SlotState =>
  s.ready ? "ready" : s.missing ? "missing" : "unwritten";

/** Its questions with nothing to ask yet, by reason. */
export function paperGaps(
  p: PastPaper,
): Record<Exclude<SlotState, "ready">, number> {
  const states = p.slots.map(slotState);
  return {
    missing: states.filter((s) => s === "missing").length,
    unwritten: states.filter((s) => s === "unwritten").length,
  };
}
