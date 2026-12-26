import { ApiError } from "./api/client";
import type { StudySection, StudySession } from "./api/types";

/** Sessions she can still go on with. */
export const isOpen = (session: Pick<StudySession, "state">) =>
  session.state === "reading" || session.state === "quizzing";

/** How far along the path is. */
export function sectionCounts(sections: Pick<StudySection, "status">[]) {
  const done = sections.filter((s) => s.status === "completed").length;
  return { done, total: sections.length };
}

/** "Slide 4" or "Slides 4–8". */
export function slidesLabel(
  section: Pick<StudySection, "page_from" | "page_to">,
) {
  return section.page_from === section.page_to
    ? `Slide ${section.page_from}`
    : `Slides ${section.page_from}–${section.page_to}`;
}

/** Whole minutes of active study, said plainly. */
export function minutesLabel(minutes: number): string {
  if (minutes < 1) return "Under a minute";
  return minutes === 1 ? "1 minute" : `${minutes} minutes`;
}

/** The start was refused because every topic is already known well: offer
 * to go over everything again. */
export function everythingKnown(error: unknown): boolean {
  return (
    error instanceof ApiError &&
    error.status === 422 &&
    error.message.startsWith("You already know every topic")
  );
}
