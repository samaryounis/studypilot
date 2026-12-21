"use client";

import { useEffect, useRef, useState } from "react";
import type { SlideNote, Stroke } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import {
  addPoint,
  pathData,
  strokesHit,
  toPoint,
  WIDTHS,
  type Ink,
  type Point,
  type Tool,
} from "./ink";

type Props = {
  ink: Ink;
  tool: Tool;
  color: string;
  onChange: (next: Ink) => void;
  /** In "view" mode a click on the slide opens the quick tools there. */
  onQuickTools: (at: Point, box: DOMRect, event: React.MouseEvent) => void;
  /** A note being written on this slide (added once it has text). */
  newNote: SlideNote | null;
  onWrite: (at: Point) => void;
  onNewNoteDone: (text: string) => void;
};

/**
 * The student's drawings and notes over one slide. Pen and highlighter draw
 * with the mouse, a finger or a stylus; the eraser removes whole lines it
 * touches; "Text" writes a note where the slide is clicked.
 */
export function InkLayer({
  ink,
  tool,
  color,
  onChange,
  onQuickTools,
  newNote,
  onWrite,
  onNewNoteDone,
}: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ width: 1, height: 1 });
  const [draft, setDraft] = useState<Ink | null>(null);
  const [editing, setEditing] = useState<number | null>(null);
  const shown = draft ?? ink;

  useEffect(() => {
    const element = box.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) =>
      setSize({
        width: entry.contentRect.width || 1,
        height: entry.contentRect.height || 1,
      }),
    );
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  const drawing = tool === "pen" || tool === "highlighter";
  const point = (e: React.PointerEvent | React.MouseEvent) =>
    toPoint(e.clientX, e.clientY, box.current!.getBoundingClientRect());

  const erase = (from: Ink, at: Point): Ink => {
    const hit = new Set(strokesHit(from.strokes, at, size.height / size.width));
    return hit.size
      ? { ...from, strokes: from.strokes.filter((_, i) => !hit.has(i)) }
      : from;
  };

  function onPointerDown(e: React.PointerEvent) {
    if (e.button !== 0 || !(drawing || tool === "eraser")) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    if (tool === "eraser") {
      setDraft(erase(ink, point(e)));
      return;
    }
    const stroke: Stroke = {
      tool,
      color,
      width: WIDTHS[tool],
      points: [point(e)],
    };
    setDraft({ ...ink, strokes: [...ink.strokes, stroke] });
  }

  function onPointerMove(e: React.PointerEvent) {
    if (!draft) return;
    if (tool === "eraser") {
      setDraft(erase(draft, point(e)));
      return;
    }
    const strokes = [...draft.strokes];
    const last = strokes[strokes.length - 1];
    strokes[strokes.length - 1] = {
      ...last,
      points: addPoint(last.points as Point[], point(e)),
    };
    setDraft({ ...draft, strokes });
  }

  function onPointerUp() {
    if (!draft) return;
    if (draft.strokes !== ink.strokes) onChange(draft);
    setDraft(null);
  }

  function onClick(e: React.MouseEvent) {
    if (e.target !== e.currentTarget && !(e.target instanceof SVGElement))
      return;
    if (tool === "text") {
      setEditing(null);
      onWrite(point(e));
    } else if (tool === "view") {
      onQuickTools(point(e), box.current!.getBoundingClientRect(), e);
    }
  }

  function saveNote(index: number, text: string) {
    setEditing(null);
    const notes = ink.notes;
    if (!notes[index]) return;
    if (!text.trim()) {
      onChange({ ...ink, notes: notes.filter((_, i) => i !== index) });
    } else if (text !== notes[index].text) {
      onChange({
        ...ink,
        notes: notes.map((n, i) => (i === index ? { ...n, text } : n)),
      });
    }
  }

  const fontSize = Math.max(11, Math.min(18, size.width * 0.017));

  return (
    <div
      ref={box}
      className={cn(
        "absolute inset-0",
        drawing && "cursor-crosshair touch-none",
        tool === "eraser" && "cursor-cell touch-none",
        tool === "text" && "cursor-text",
      )}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerCancel={onPointerUp}
      onClick={onClick}
    >
      <svg
        className="absolute inset-0 h-full w-full"
        viewBox={`0 0 ${size.width} ${size.height}`}
        aria-hidden
      >
        {shown.strokes.map((stroke, i) => (
          <path
            key={i}
            d={pathData(stroke.points as Point[], size.width, size.height)}
            fill="none"
            stroke={stroke.color}
            strokeWidth={stroke.width * size.width}
            strokeLinecap={stroke.tool === "highlighter" ? "butt" : "round"}
            strokeLinejoin="round"
            strokeOpacity={stroke.tool === "highlighter" ? 0.35 : 1}
            style={
              stroke.tool === "highlighter"
                ? { mixBlendMode: "multiply" }
                : undefined
            }
          />
        ))}
      </svg>
      {shown.notes.map((note, i) => (
        <NoteBox
          key={`${i}-${note.x}-${note.y}`}
          note={note}
          fontSize={fontSize}
          editing={editing === i}
          interactive={!drawing}
          onOpen={() => (tool === "eraser" ? saveNote(i, "") : setEditing(i))}
          onSave={(text) => saveNote(i, text)}
        />
      ))}
      {newNote && (
        <NoteBox
          key={`new-${newNote.x}-${newNote.y}`}
          note={newNote}
          fontSize={fontSize}
          editing
          interactive
          onOpen={() => {}}
          onSave={onNewNoteDone}
        />
      )}
    </div>
  );
}

function NoteBox({
  note,
  fontSize,
  editing,
  interactive,
  onOpen,
  onSave,
}: {
  note: SlideNote;
  fontSize: number;
  editing: boolean;
  interactive: boolean;
  onOpen: () => void;
  onSave: (text: string) => void;
}) {
  const style: React.CSSProperties = {
    left: `${note.x * 100}%`,
    top: `${note.y * 100}%`,
    fontSize,
    color: note.color,
    borderColor: note.color,
    maxWidth: `${Math.max(0, (1 - note.x) * 100)}%`,
  };

  if (editing) return <NoteEditor note={note} style={style} onSave={onSave} />;

  return (
    <button
      type="button"
      dir="auto"
      onClick={(e) => {
        e.stopPropagation();
        onOpen();
      }}
      onPointerDown={(e) => e.stopPropagation()}
      className={cn(
        "absolute rounded-md border-l-4 bg-white/90 px-2 py-1 text-start leading-snug whitespace-pre-wrap shadow-sm",
        interactive
          ? "hover:ring-2 hover:ring-stone-300"
          : "pointer-events-none",
      )}
      style={style}
      aria-label={`Note: ${note.text}`}
    >
      {note.text}
    </button>
  );
}

/** Writing a note: starts with its current text, saves when it loses focus. */
function NoteEditor({
  note,
  style,
  onSave,
}: {
  note: SlideNote;
  style: React.CSSProperties;
  onSave: (text: string) => void;
}) {
  const [text, setText] = useState(note.text);
  const saved = useRef(false);
  // Once only: "Done" or "Delete", then losing focus, must not save twice.
  const finish = (value: string) => {
    if (saved.current) return;
    saved.current = true;
    onSave(value);
  };
  return (
    <div
      className="absolute z-10 w-64 rounded-lg border-2 bg-white p-1 shadow-lg"
      style={style}
      onClick={(e) => e.stopPropagation()}
      onPointerDown={(e) => e.stopPropagation()}
    >
      <textarea
        autoFocus
        dir="auto"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onBlur={() => finish(text)}
        onKeyDown={(e) => {
          if (e.key === "Escape") e.currentTarget.blur();
        }}
        rows={Math.min(8, Math.max(2, text.split("\n").length))}
        maxLength={2000}
        placeholder="Write a note…"
        aria-label="Note"
        className="block w-full resize-none bg-transparent px-1 leading-snug outline-none"
      />
      <div className="flex justify-end gap-1 pt-1 text-xs">
        <button
          type="button"
          onMouseDown={(e) => e.preventDefault()}
          onClick={() => finish("")}
          className="rounded px-2 py-0.5 text-stone-500 hover:bg-stone-100"
        >
          Delete
        </button>
        <button
          type="button"
          onMouseDown={(e) => e.preventDefault()}
          onClick={() => finish(text)}
          className="rounded bg-stone-800 px-2 py-0.5 text-white"
        >
          Done
        </button>
      </div>
    </div>
  );
}
