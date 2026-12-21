"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { CardsDialog, cardSource } from "@/components/flashcards/CardsDialog";
import type { Citation, QuizCreate } from "@/lib/api/types";
import { useCreateQuiz } from "@/hooks/useQuiz";
import { ErrorNote, Spinner } from "@/components/ui/Feedback";

const QUIZ_QUESTIONS = 3;
const ARABIC = /[\u0600-\u06FF]/;

// What each chip sends, in the language of the question it follows.
const ASK = {
  simpler: {
    en: "Explain that again more simply, please.",
    ar: "اشرحها تاني بطريقة أبسط",
  },
  example: { en: "Give me an example of that.", ar: "اديني مثال على كده" },
};

/**
 * Quick replies under the latest answer: "Simpler please" and "Give an
 * example" ask the tutor; "Quiz me on this" makes a short quiz from the
 * slides the answer came from.
 */
export function FollowUps({
  question,
  citations,
  onSend,
  disabled,
}: {
  question: string;
  citations: Citation[];
  onSend: (text: string) => void;
  disabled: boolean;
}) {
  const create = useCreateQuiz();
  const router = useRouter();
  const lang = ARABIC.test(question) ? "ar" : "en";
  const quiz = quizFor(citations);
  const cards = cardSource(citations);
  const [making, setMaking] = useState(false);
  const chip =
    "rounded-full px-3.5 py-2 text-[13px] font-bold transition-[filter] hover:brightness-95 disabled:opacity-60";

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          disabled={disabled}
          onClick={() => onSend(ASK.simpler[lang])}
          className={`${chip} bg-[#FFF1D6] text-[#7A4F00]`}
        >
          Simpler please
        </button>
        <button
          type="button"
          disabled={disabled}
          onClick={() => onSend(ASK.example[lang])}
          className={`${chip} bg-[#E8F7F3] text-[#0B6B58]`}
        >
          Give an example
        </button>
        {quiz && (
          <button
            type="button"
            disabled={disabled || create.isPending}
            onClick={() =>
              create.mutate(quiz, {
                onSuccess: (q) =>
                  router.push(`/quizzes/${q.id}?asked=${QUIZ_QUESTIONS}`),
              })
            }
            className={`${chip} inline-flex items-center gap-1.5 bg-brand-100 text-brand-800`}
          >
            {create.isPending && <Spinner className="size-3" />}
            {create.isPending ? "Writing questions…" : "Quiz me on this"}
          </button>
        )}
        {cards && (
          <button
            type="button"
            disabled={disabled}
            onClick={() => setMaking(true)}
            className={`${chip} bg-[#EEF0FF] text-[#3B3FA8]`}
          >
            🃏 Make flashcards
          </button>
        )}
      </div>
      <ErrorNote error={create.error} />
      {making && cards && (
        <CardsDialog source={cards} onClose={() => setMaking(false)} />
      )}
    </div>
  );
}

/** A quiz on the cited slides: one file with its slide range, or the files. */
export function quizFor(citations: Citation[]): QuizCreate | null {
  if (citations.length === 0) return null;
  const files = [...new Set(citations.map((c) => c.material_id))].slice(
    0,
    QUIZ_QUESTIONS,
  );
  if (files.length > 1) return { material_ids: files, count: QUIZ_QUESTIONS };
  return {
    material_ids: files,
    page_from: Math.min(...citations.map((c) => c.page_start)),
    page_to: Math.max(...citations.map((c) => c.page_end)),
    count: QUIZ_QUESTIONS,
  };
}
