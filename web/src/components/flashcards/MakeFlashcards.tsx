"use client";

import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { ErrorNote, Spinner } from "@/components/ui/Feedback";
import {
  useDraftFlashcards,
  useEditFlashcard,
  useKeepFlashcards,
} from "@/hooks/useReview";
import { slidesLabel, type SlideRange } from "@/lib/api/review";
import type { Flashcard } from "@/lib/api/types";
import { cn } from "@/lib/cn";

type Edit = { front: string; back: string };

/**
 * Making flashcards from some slides: the AI writes them, the student picks
 * (and may fix) the ones worth keeping, and those go into their review.
 * Used in the slide reader and under chat answers.
 */
export function MakeFlashcards({
  materialId,
  ranges,
  onDone,
}: {
  materialId: string;
  ranges: SlideRange[];
  onDone?: () => void;
}) {
  const draft = useDraftFlashcards();
  const keep = useKeepFlashcards();
  const edit = useEditFlashcard();
  const [cards, setCards] = useState<Flashcard[] | null>(null);
  const [skipped, setSkipped] = useState<Set<string>>(new Set());
  const [edits, setEdits] = useState<Record<string, Edit>>({});
  const [editing, setEditing] = useState<string | null>(null);
  const [kept, setKept] = useState<number | null>(null);

  const slides = slidesLabel(ranges);

  const make = () => {
    setKept(null);
    setSkipped(new Set());
    setEdits({});
    draft.mutate(
      { materialId, ranges },
      { onSuccess: (r) => setCards(r.cards) },
    );
  };

  const chosen = (cards ?? []).filter((c) => !skipped.has(c.id));
  const saving = keep.isPending || edit.isPending;

  const add = async () => {
    for (const card of chosen) {
      const changed = edits[card.id];
      if (
        changed &&
        (changed.front !== card.front || changed.back !== card.back)
      ) {
        await edit.mutateAsync({ cardId: card.id, body: changed });
      }
    }
    keep.mutate(
      chosen.map((c) => c.id),
      {
        onSuccess: (r) => {
          setKept(r.kept);
          setCards(null);
          onDone?.();
        },
      },
    );
  };

  if (kept !== null) {
    return (
      <div className="space-y-3">
        <p className="rounded-xl bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
          ✓ {kept} {kept === 1 ? "card" : "cards"} added. You&apos;ll find them
          in{" "}
          <Link href="/review" className="font-semibold underline">
            Review
          </Link>{" "}
          (top bar), and they come back when it&apos;s time to review them.
        </p>
        <Button size="sm" variant="secondary" onClick={make}>
          Make more from {slides}
        </Button>
      </div>
    );
  }

  if (draft.isPending) {
    return (
      <p className="flex items-center gap-2 py-4 text-sm text-stone-600">
        <Spinner className="size-4" /> Writing flashcards from {slides}… (about
        15 seconds)
      </p>
    );
  }

  if (!cards) {
    return (
      <div className="space-y-2">
        <Button size="sm" onClick={make}>
          🃏 Make flashcards from {slides}
        </Button>
        <p className="text-xs text-stone-500">
          About 3 cards per slide. You choose which ones to keep.
        </p>
        <ErrorNote error={draft.error} />
      </div>
    );
  }

  if (cards.length === 0) {
    return (
      <div className="space-y-2">
        <p className="text-sm text-stone-600">
          The AI found nothing on {slides} worth a card. Try other slides.
        </p>
        <Button size="sm" variant="secondary" onClick={make}>
          Try again
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <p className="text-sm text-stone-600">
        Untick the cards you don&apos;t want, fix any you like, then add them.
      </p>
      <ul className="space-y-2">
        {cards.map((card) => {
          const off = skipped.has(card.id);
          const shown = edits[card.id] ?? {
            front: card.front,
            back: card.back,
          };
          return (
            <li
              key={card.id}
              className={cn(
                "rounded-xl border bg-white p-3 text-sm",
                off ? "border-stone-200 opacity-50" : "border-brand-200",
              )}
            >
              <div className="flex items-start gap-2">
                <input
                  type="checkbox"
                  checked={!off}
                  aria-label={`Keep: ${shown.front}`}
                  onChange={() =>
                    setSkipped((s) => {
                      const next = new Set(s);
                      if (off) next.delete(card.id);
                      else next.add(card.id);
                      return next;
                    })
                  }
                  className="mt-1 size-4 shrink-0 accent-brand-600"
                />
                {editing === card.id ? (
                  <div className="min-w-0 flex-1 space-y-1.5">
                    <textarea
                      dir="auto"
                      value={shown.front}
                      aria-label="Front"
                      maxLength={500}
                      rows={2}
                      onChange={(e) =>
                        setEdits((all) => ({
                          ...all,
                          [card.id]: { ...shown, front: e.target.value },
                        }))
                      }
                      className="block w-full resize-none rounded-lg border border-stone-300 px-2 py-1 font-semibold"
                    />
                    <textarea
                      dir="auto"
                      value={shown.back}
                      aria-label="Back"
                      maxLength={500}
                      rows={2}
                      onChange={(e) =>
                        setEdits((all) => ({
                          ...all,
                          [card.id]: { ...shown, back: e.target.value },
                        }))
                      }
                      className="block w-full resize-none rounded-lg border border-stone-300 px-2 py-1"
                    />
                    <button
                      type="button"
                      onClick={() => setEditing(null)}
                      disabled={!shown.front.trim() || !shown.back.trim()}
                      className="rounded-lg bg-stone-800 px-2.5 py-1 text-xs font-semibold text-white disabled:opacity-50"
                    >
                      Done
                    </button>
                  </div>
                ) : (
                  <div className="min-w-0 flex-1" dir="auto">
                    <p className="font-semibold text-ink">{shown.front}</p>
                    <p className="mt-1 text-stone-600">{shown.back}</p>
                    <p className="mt-1 flex gap-3 text-xs text-stone-400">
                      <span>Slide {card.page}</span>
                      <button
                        type="button"
                        onClick={() => setEditing(card.id)}
                        className="font-semibold text-brand-700 hover:underline"
                      >
                        Edit
                      </button>
                    </p>
                  </div>
                )}
              </div>
            </li>
          );
        })}
      </ul>
      <div className="flex flex-wrap items-center gap-2">
        <Button
          size="sm"
          onClick={add}
          disabled={chosen.length === 0 || saving || editing !== null}
        >
          {saving && <Spinner className="size-3" />}
          Add {chosen.length} to my review
        </Button>
        <Button
          size="sm"
          variant="ghost"
          onClick={() => setCards(null)}
          disabled={saving}
        >
          Discard
        </Button>
      </div>
      <ErrorNote error={keep.error ?? edit.error} />
    </div>
  );
}
