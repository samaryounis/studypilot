"use client";

import Link from "next/link";
import { useState } from "react";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import {
  useDeleteFlashcard,
  useEditFlashcard,
  useFlashcards,
} from "@/hooks/useReview";
import type { Flashcard } from "@/lib/api/types";

/** All the student's cards, by course and file, to read, fix or delete. */
export function MyCards() {
  const cards = useFlashcards();
  if (cards.isPending) return <Loading label="Loading your cards…" />;
  if (cards.isError) return <ErrorNote error={cards.error} />;
  if (cards.data.length === 0) {
    return (
      <p className="rounded-2xl bg-white p-6 text-sm text-stone-600 shadow-sm">
        No cards yet. Open a file&apos;s slides and press 🃏 Flashcards, or
        press &quot;Make flashcards&quot; under a chat answer.
      </p>
    );
  }

  const files = new Map<string, Flashcard[]>();
  for (const card of cards.data) {
    const list = files.get(card.material_id) ?? [];
    list.push(card);
    files.set(card.material_id, list);
  }

  return (
    <div className="space-y-5">
      {[...files.values()].map((list) => (
        <section
          key={list[0].material_id}
          className="rounded-2xl bg-white p-4 shadow-sm sm:p-5"
        >
          <h3 className="font-bold text-ink">{list[0].file_name}</h3>
          <p className="text-xs text-stone-500">
            {list[0].course_name} · {list.length}{" "}
            {list.length === 1 ? "card" : "cards"}
          </p>
          <ul className="mt-3 divide-y divide-stone-100">
            {list.map((card) => (
              <CardRow key={card.id} card={card} />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

function CardRow({ card }: { card: Flashcard }) {
  const edit = useEditFlashcard();
  const remove = useDeleteFlashcard();
  const [editing, setEditing] = useState(false);
  const [front, setFront] = useState(card.front);
  const [back, setBack] = useState(card.back);

  if (editing) {
    return (
      <li className="space-y-2 py-3">
        <textarea
          dir="auto"
          value={front}
          onChange={(e) => setFront(e.target.value)}
          aria-label="Front"
          rows={2}
          maxLength={500}
          className="block w-full resize-none rounded-lg border border-stone-300 px-2 py-1 text-sm font-semibold"
        />
        <textarea
          dir="auto"
          value={back}
          onChange={(e) => setBack(e.target.value)}
          aria-label="Back"
          rows={2}
          maxLength={500}
          className="block w-full resize-none rounded-lg border border-stone-300 px-2 py-1 text-sm"
        />
        <div className="flex gap-2 text-sm">
          <button
            type="button"
            disabled={!front.trim() || !back.trim() || edit.isPending}
            onClick={() =>
              edit.mutate(
                { cardId: card.id, body: { front, back } },
                { onSuccess: () => setEditing(false) },
              )
            }
            className="rounded-lg bg-stone-800 px-3 py-1 font-semibold text-white disabled:opacity-50"
          >
            Save
          </button>
          <button
            type="button"
            onClick={() => setEditing(false)}
            className="rounded-lg px-3 py-1 text-stone-600 hover:bg-stone-100"
          >
            Cancel
          </button>
        </div>
        <ErrorNote error={edit.error} />
      </li>
    );
  }

  return (
    <li className="flex items-start gap-3 py-3 text-sm">
      <div className="min-w-0 flex-1" dir="auto">
        <p className="font-semibold text-ink">{card.front}</p>
        <p className="mt-0.5 text-stone-600">{card.back}</p>
      </div>
      <div className="flex shrink-0 items-center gap-2 text-xs">
        <Link
          href={`/materials/${card.material_id}?page=${card.page}`}
          className="font-semibold text-brand-700 hover:underline"
        >
          Slide {card.page}
        </Link>
        <button
          type="button"
          onClick={() => setEditing(true)}
          className="text-stone-500 hover:text-ink"
        >
          Edit
        </button>
        <button
          type="button"
          disabled={remove.isPending}
          onClick={() =>
            window.confirm("Delete this card?") && remove.mutate(card.id)
          }
          className="text-red-600 hover:text-red-800"
        >
          Delete
        </button>
      </div>
    </li>
  );
}
