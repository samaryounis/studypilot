"use client";

import { useState } from "react";
import type { Flashcard } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { MakeFlashcards } from "./MakeFlashcards";

type Range = "slide" | "topic" | "custom";

/**
 * The flashcards panel beside the slides: make cards from this slide, the
 * topic, or any slides, and see the cards already made from this slide.
 */
export function CardsPanel({
  materialId,
  current,
  pageCount,
  topic,
  cards,
  onClose,
}: {
  materialId: string;
  current: number;
  pageCount: number;
  topic: { from: number; to: number } | null;
  cards: Flashcard[];
  onClose: () => void;
}) {
  const [range, setRange] = useState<Range>("slide");
  const [from, setFrom] = useState(String(current));
  const [to, setTo] = useState(String(Math.min(pageCount, current + 4)));

  const clamp = (v: string) => Math.min(pageCount, Math.max(1, Number(v) || 1));
  const [pageFrom, pageTo] =
    range === "slide"
      ? [current, current]
      : range === "topic" && topic
        ? [topic.from, topic.to]
        : [clamp(from), Math.max(clamp(from), clamp(to))];
  const here = cards.filter((c) => c.page === current);

  const choice = (value: Range, label: string) => (
    <label
      className={cn(
        "flex cursor-pointer items-center gap-2 rounded-lg px-2 py-1.5 text-sm",
        range === value
          ? "bg-brand-50 font-semibold text-brand-900"
          : "text-stone-700",
      )}
    >
      <input
        type="radio"
        name="card-range"
        checked={range === value}
        onChange={() => setRange(value)}
        className="accent-brand-600"
      />
      {label}
    </label>
  );

  return (
    <aside
      className="absolute inset-y-0 right-0 z-30 flex w-full max-w-sm flex-col border-l border-stone-200 bg-stone-50 shadow-xl"
      aria-label="Flashcards"
    >
      <div className="flex items-center justify-between border-b border-stone-200 bg-white px-4 py-3">
        <h2 className="font-bold text-ink">🃏 Flashcards</h2>
        <button
          type="button"
          onClick={onClose}
          className="rounded-lg px-2 py-1 text-sm text-stone-500 hover:bg-stone-100"
          aria-label="Close flashcards"
        >
          ✕
        </button>
      </div>
      <div className="flex-1 space-y-5 overflow-y-auto p-4">
        <section className="space-y-2">
          <h3 className="text-xs font-bold tracking-wide text-stone-500 uppercase">
            Make cards from
          </h3>
          <div className="space-y-0.5">
            {choice("slide", `This slide (${current})`)}
            {topic &&
              choice("topic", `This topic (slides ${topic.from}–${topic.to})`)}
            {choice("custom", "Slides…")}
            {range === "custom" && (
              <div className="flex items-center gap-2 ps-8 text-sm text-stone-600">
                <input
                  value={from}
                  onChange={(e) => setFrom(e.target.value.replace(/\D/g, ""))}
                  inputMode="numeric"
                  aria-label="From slide"
                  className="w-14 rounded-md border border-stone-300 px-2 py-1 text-center"
                />
                to
                <input
                  value={to}
                  onChange={(e) => setTo(e.target.value.replace(/\D/g, ""))}
                  inputMode="numeric"
                  aria-label="To slide"
                  className="w-14 rounded-md border border-stone-300 px-2 py-1 text-center"
                />
              </div>
            )}
          </div>
          <div className="pt-1">
            <MakeFlashcards
              key={range}
              materialId={materialId}
              ranges={[{ from: pageFrom, to: pageTo }]}
            />
          </div>
        </section>

        <section className="space-y-2">
          <h3 className="text-xs font-bold tracking-wide text-stone-500 uppercase">
            Your cards from slide {current}
          </h3>
          {here.length === 0 ? (
            <p className="text-sm text-stone-500">None yet.</p>
          ) : (
            <ul className="space-y-2">
              {here.map((card) => (
                <FlipCard key={card.id} card={card} />
              ))}
            </ul>
          )}
          <p className="text-xs text-stone-400">
            {cards.length} {cards.length === 1 ? "card" : "cards"} from this
            file in total.
          </p>
        </section>
      </div>
    </aside>
  );
}

function FlipCard({ card }: { card: Flashcard }) {
  const [open, setOpen] = useState(false);
  return (
    <li>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="w-full rounded-xl border border-stone-200 bg-white p-3 text-start text-sm hover:border-brand-300"
        dir="auto"
      >
        <span className="block font-semibold text-ink">{card.front}</span>
        {open ? (
          <span className="mt-1 block text-stone-600">{card.back}</span>
        ) : (
          <span className="mt-1 block text-xs text-stone-400">
            Tap to see the answer
          </span>
        )}
      </button>
    </li>
  );
}
