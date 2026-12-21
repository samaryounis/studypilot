"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/cn";
import { COLORS, type Tool } from "./ink";

const TOOLS: { tool: Tool; icon: string; label: string }[] = [
  { tool: "view", icon: "👆", label: "Scroll" },
  { tool: "pen", icon: "✏️", label: "Pen" },
  { tool: "highlighter", icon: "🖍️", label: "Highlight" },
  { tool: "text", icon: "T", label: "Text" },
  { tool: "eraser", icon: "🧽", label: "Eraser" },
];

const COLOR_NAMES: Record<string, string> = {
  "#1c1917": "Black",
  "#e11d48": "Red",
  "#2563eb": "Blue",
  "#16a34a": "Green",
  "#facc15": "Yellow",
  "#9333ea": "Purple",
};

type Props = {
  backHref: string;
  fileName: string;
  current: number;
  pageCount: number;
  onGo: (page: number) => void;
  zoom: number;
  canZoomOut: boolean;
  canZoomIn: boolean;
  onZoom: (step: number) => void;
  tool: Tool;
  onTool: (tool: Tool) => void;
  color: string;
  onColor: (color: string) => void;
  onUndo: () => void;
  onClear: () => void;
  cardsOpen: boolean;
  onCards: () => void;
  saveState: "saved" | "saving" | "failed";
};

/** The bar over the slides: where you are, jump, zoom, and the drawing tools. */
export function ReaderToolbar(props: Props) {
  const { current, pageCount, onGo } = props;
  const [typed, setTyped] = useState<string | null>(null);

  const go = () => {
    const n = Number(typed);
    if (Number.isInteger(n)) onGo(Math.min(pageCount, Math.max(1, n)));
    setTyped(null);
  };

  return (
    <div className="z-20 shrink-0 border-b border-stone-200 bg-white">
      <div className="flex items-center gap-2 px-3 pt-2 sm:px-4">
        <Link
          href={props.backHref}
          className="shrink-0 rounded-lg px-2 py-1 text-sm text-stone-500 hover:bg-stone-100 hover:text-stone-900"
        >
          ← Back
        </Link>
        <p
          className="min-w-0 flex-1 truncate text-sm font-semibold text-ink"
          title={props.fileName}
        >
          {props.fileName}
        </p>
        <div className="flex shrink-0 items-center gap-1 text-sm">
          <IconButton
            label="Previous slide"
            disabled={current <= 1}
            onClick={() => onGo(current - 1)}
          >
            ‹
          </IconButton>
          <label className="flex items-center gap-1 text-stone-500">
            <span className="hidden sm:inline">Slide</span>
            <input
              value={typed ?? String(current)}
              onChange={(e) => setTyped(e.target.value.replace(/\D/g, ""))}
              onFocus={(e) => {
                setTyped(String(current));
                e.target.select();
              }}
              onBlur={go}
              onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
              inputMode="numeric"
              aria-label="Go to slide"
              className="w-10 rounded-md border border-stone-300 px-1 py-0.5 text-center font-semibold text-ink"
            />
            <span>/ {pageCount}</span>
          </label>
          <IconButton
            label="Next slide"
            disabled={current >= pageCount}
            onClick={() => onGo(current + 1)}
          >
            ›
          </IconButton>
        </div>
        <div className="hidden shrink-0 items-center gap-1 border-l border-stone-200 pl-2 text-sm sm:flex">
          <IconButton
            label="Zoom out"
            disabled={!props.canZoomOut}
            onClick={() => props.onZoom(-1)}
          >
            −
          </IconButton>
          <span className="w-11 text-center text-stone-600 tabular-nums">
            {Math.round(props.zoom * 100)}%
          </span>
          <IconButton
            label="Zoom in"
            disabled={!props.canZoomIn}
            onClick={() => props.onZoom(1)}
          >
            +
          </IconButton>
        </div>
      </div>

      <div className="flex items-center gap-2 overflow-x-auto px-3 py-2 sm:px-4">
        <div
          className="flex shrink-0 rounded-xl bg-stone-100 p-0.5"
          role="group"
          aria-label="Tools"
        >
          {TOOLS.map(({ tool, icon, label }) => (
            <button
              key={tool}
              type="button"
              onClick={() => props.onTool(tool)}
              aria-pressed={props.tool === tool}
              title={label}
              className={cn(
                "flex items-center gap-1 rounded-[10px] px-2.5 py-1 text-sm whitespace-nowrap",
                props.tool === tool
                  ? "bg-white font-semibold text-ink shadow-sm"
                  : "text-stone-600 hover:text-ink",
              )}
            >
              <span
                aria-hidden
                className={tool === "text" ? "font-serif font-bold" : ""}
              >
                {icon}
              </span>
              <span className="hidden md:inline">{label}</span>
            </button>
          ))}
        </div>
        <ColorDots color={props.color} onColor={props.onColor} />
        <button
          type="button"
          onClick={props.onCards}
          aria-pressed={props.cardsOpen}
          className={cn(
            "shrink-0 rounded-xl px-3 py-1 text-sm font-semibold whitespace-nowrap",
            props.cardsOpen
              ? "bg-brand-600 text-white"
              : "bg-brand-50 text-brand-800 hover:bg-brand-100",
          )}
        >
          🃏 Flashcards
        </button>
        <div className="ml-auto flex shrink-0 items-center gap-1">
          <span
            className={cn(
              "hidden text-xs sm:inline",
              props.saveState === "failed"
                ? "font-semibold text-red-600"
                : "text-stone-400",
            )}
            role="status"
          >
            {props.saveState === "saving"
              ? "Saving…"
              : props.saveState === "failed"
                ? "Couldn't save. Check your connection."
                : "Notes saved"}
          </span>
          <button
            type="button"
            onClick={props.onUndo}
            title="Undo (Ctrl+Z)"
            className="rounded-lg px-2 py-1 text-sm whitespace-nowrap text-stone-600 hover:bg-stone-100"
          >
            ↶ Undo
          </button>
          <button
            type="button"
            onClick={props.onClear}
            className="rounded-lg px-2 py-1 text-sm whitespace-nowrap text-stone-600 hover:bg-stone-100"
          >
            Clear slide
          </button>
        </div>
      </div>
    </div>
  );
}

function ColorDots({
  color,
  onColor,
}: {
  color: string;
  onColor: (color: string) => void;
}) {
  return (
    <div
      className="flex shrink-0 items-center gap-1.5"
      role="group"
      aria-label="Colour"
    >
      {COLORS.map((c) => (
        <button
          key={c}
          type="button"
          onClick={() => onColor(c)}
          aria-pressed={color === c}
          aria-label={COLOR_NAMES[c]}
          title={COLOR_NAMES[c]}
          className={cn(
            "size-6 rounded-full border-2 transition-transform",
            color === c
              ? "scale-110 border-white ring-2 ring-stone-700"
              : "border-white ring-1 ring-stone-300",
          )}
          style={{ backgroundColor: c }}
        />
      ))}
    </div>
  );
}

function IconButton({
  label,
  disabled,
  onClick,
  children,
}: {
  label: string;
  disabled?: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-label={label}
      title={label}
      className="flex size-8 items-center justify-center rounded-lg text-lg text-stone-600 hover:bg-stone-100 disabled:text-stone-300 disabled:hover:bg-transparent"
    >
      {children}
    </button>
  );
}

/** The small menu that opens where the slide is clicked: draw, highlight,
 * or write a note right there, in the chosen colour. */
export function QuickTools({
  left,
  top,
  color,
  onColor,
  onPick,
  onClose,
}: {
  left: number;
  top: number;
  color: string;
  onColor: (color: string) => void;
  onPick: (tool: "pen" | "highlighter" | "text") => void;
  onClose: () => void;
}) {
  const menu = useRef<HTMLDivElement>(null);
  const [place, setPlace] = useState({ left, top });

  // Kept inside the slide area, even near its right or bottom edge.
  useEffect(() => {
    const element = menu.current;
    const frame = element?.parentElement;
    if (!element || !frame) return;
    setPlace({
      left: Math.max(
        8,
        Math.min(left, frame.clientWidth - element.offsetWidth - 8),
      ),
      top:
        top + element.offsetHeight + 16 > frame.clientHeight
          ? top - element.offsetHeight - 8
          : top + 8,
    });
  }, [left, top]);

  useEffect(() => {
    const onDown = (e: PointerEvent) => {
      if (!menu.current?.contains(e.target as Node)) onClose();
    };
    // Next tick: the click that opened the menu must not close it.
    const timer = setTimeout(
      () => window.addEventListener("pointerdown", onDown),
      0,
    );
    return () => {
      clearTimeout(timer);
      window.removeEventListener("pointerdown", onDown);
    };
  }, [onClose]);

  const pick = (
    label: string,
    icon: string,
    tool: "pen" | "highlighter" | "text",
  ) => (
    <button
      type="button"
      onClick={() => onPick(tool)}
      className="flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm font-medium whitespace-nowrap text-ink hover:bg-stone-100"
    >
      <span
        aria-hidden
        className={tool === "text" ? "font-serif font-bold" : ""}
      >
        {icon}
      </span>
      {label}
    </button>
  );

  return (
    <div
      ref={menu}
      role="menu"
      aria-label="Draw or write here"
      className="absolute z-30 flex flex-col gap-2 rounded-2xl border border-stone-200 bg-white p-2 shadow-xl"
      style={place}
    >
      <div className="flex gap-1">
        {pick("Write here", "T", "text")}
        {pick("Draw", "✏️", "pen")}
        {pick("Highlight", "🖍️", "highlighter")}
      </div>
      <div className="px-1">
        <ColorDots color={color} onColor={onColor} />
      </div>
    </div>
  );
}
