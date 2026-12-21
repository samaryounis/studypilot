import { apiFetch } from "./client";
import type {
  Flashcard,
  FlashcardUpdate,
  ReviewAnswer,
  ReviewDue,
} from "./types";

export type SlideRange = { from: number; to: number };

/** The AI writes cards from these slides; they are drafts until kept. */
export const draftFlashcards = (materialId: string, ranges: SlideRange[]) =>
  apiFetch<{ cards: Flashcard[] }>(
    `/materials/${materialId}/flashcards/draft`,
    {
      method: "POST",
      body: JSON.stringify({
        ranges: ranges.map((r) => ({ page_from: r.from, page_to: r.to })),
      }),
    },
  );

/** "slide 4", "slides 4–7", "slides 4–7, 23–24" */
export function slidesLabel(ranges: SlideRange[]): string {
  const parts = ranges.map((r) =>
    r.from === r.to ? `${r.from}` : `${r.from}–${r.to}`,
  );
  const single = ranges.length === 1 && ranges[0].from === ranges[0].to;
  return `${single ? "slide" : "slides"} ${parts.join(", ")}`;
}

export const keepFlashcards = (cardIds: string[]) =>
  apiFetch<{ kept: number }>(`/flashcards/keep`, {
    method: "POST",
    body: JSON.stringify({ card_ids: cardIds }),
  });

export const listFlashcards = (materialId?: string) =>
  apiFetch<Flashcard[]>(
    `/flashcards${materialId ? `?material_id=${materialId}` : ""}`,
  );

export const updateFlashcard = (cardId: string, body: FlashcardUpdate) =>
  apiFetch<Flashcard>(`/flashcards/${cardId}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });

export const deleteFlashcard = (cardId: string) =>
  apiFetch<void>(`/flashcards/${cardId}`, { method: "DELETE" });

export const getReviewCount = () => apiFetch<{ due: number }>(`/review/count`);

export const getReviewDue = () => apiFetch<ReviewDue>(`/review/due`);

export const answerReview = (itemId: string, body: ReviewAnswer) =>
  apiFetch<{ interval_days: number; next_review: string }>(
    `/review/${itemId}/answer`,
    {
      method: "POST",
      body: JSON.stringify(body),
    },
  );
