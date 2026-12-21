import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  answerReview,
  deleteFlashcard,
  draftFlashcards,
  getReviewCount,
  getReviewDue,
  keepFlashcards,
  listFlashcards,
  updateFlashcard,
  type SlideRange,
} from "@/lib/api/review";
import type { FlashcardUpdate, ReviewAnswer } from "@/lib/api/types";
import { keys } from "@/lib/queryKeys";

/** The student's kept cards: of one file, or all of them. */
export function useFlashcards(materialId?: string) {
  return useQuery({
    queryKey: keys.flashcards(materialId),
    queryFn: () => listFlashcards(materialId),
  });
}

/** Ask the AI for cards (drafts) from a range of slides. */
export function useDraftFlashcards() {
  return useMutation({
    mutationFn: (a: { materialId: string; ranges: SlideRange[] }) =>
      draftFlashcards(a.materialId, a.ranges),
  });
}

function useRefreshCards() {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: keys.flashcards() });
    void queryClient.invalidateQueries({ queryKey: ["review"] });
  };
}

export function useKeepFlashcards() {
  const refresh = useRefreshCards();
  return useMutation({ mutationFn: keepFlashcards, onSuccess: refresh });
}

export function useEditFlashcard() {
  const refresh = useRefreshCards();
  return useMutation({
    mutationFn: (a: { cardId: string; body: FlashcardUpdate }) =>
      updateFlashcard(a.cardId, a.body),
    onSuccess: refresh,
  });
}

export function useDeleteFlashcard() {
  const refresh = useRefreshCards();
  return useMutation({ mutationFn: deleteFlashcard, onSuccess: refresh });
}

/** How many reviews are due today (the header button). */
export function useReviewCount() {
  return useQuery({
    queryKey: keys.reviewCount(),
    queryFn: getReviewCount,
    refetchInterval: 10 * 60_000,
  });
}

/** Today's review session. Fetched once; answers don't refetch it, so the
 * session keeps its order while the student works through it. */
export function useReviewDue() {
  return useQuery({
    queryKey: keys.reviewDue(),
    queryFn: getReviewDue,
    staleTime: Infinity,
    refetchOnWindowFocus: false,
  });
}

export function useAnswerReview() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (a: { itemId: string; body: ReviewAnswer }) =>
      answerReview(a.itemId, a.body),
    onSuccess: () =>
      void queryClient.invalidateQueries({ queryKey: keys.reviewCount() }),
  });
}
