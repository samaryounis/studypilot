// Drawings and notes on a slide. Every position is a fraction (0–1) of the
// slide's width and height, so they stay in place at any size or zoom.

import type { SlideNote, Stroke } from "@/lib/api/types";

export type Point = [number, number];
export type Ink = { strokes: Stroke[]; notes: SlideNote[] };
export type Tool = "view" | "pen" | "highlighter" | "text" | "eraser";

export const EMPTY_INK: Ink = { strokes: [], notes: [] };

export const COLORS = [
  "#1c1917",
  "#e11d48",
  "#2563eb",
  "#16a34a",
  "#facc15",
  "#9333ea",
] as const;

/** Line widths, as fractions of the slide's width. */
export const WIDTHS = { pen: 0.0035, highlighter: 0.022 } as const;

const round = (n: number) =>
  Math.round(Math.min(1, Math.max(0, n)) * 10000) / 10000;

/** A point under the pointer, as fractions of the box it is in. */
export function toPoint(clientX: number, clientY: number, box: DOMRect): Point {
  return [
    round((clientX - box.left) / box.width),
    round((clientY - box.top) / box.height),
  ];
}

/** Drops points too close to the last kept one (a mouse reports many), so a
 * stroke stays small to save. */
export function addPoint(
  points: Point[],
  next: Point,
  minGap = 0.002,
): Point[] {
  const last = points[points.length - 1];
  if (last && Math.hypot(next[0] - last[0], next[1] - last[1]) < minGap)
    return points;
  return [...points, next];
}

/** An SVG path through the points, drawn in a box `width` × `height`. */
export function pathData(
  points: Point[],
  width: number,
  height: number,
): string {
  if (points.length === 0) return "";
  const [first, ...rest] = points.map(
    ([x, y]) => `${(x * width).toFixed(1)} ${(y * height).toFixed(1)}`,
  );
  // One point (a tap) still shows as a dot: a zero-length line with round caps.
  return rest.length === 0
    ? `M ${first} L ${first}`
    : `M ${first} L ${rest.join(" L ")}`;
}

function distanceToSegment(
  p: Point,
  a: Point,
  b: Point,
  aspect: number,
): number {
  // Measure in slide-width units, so "near" means the same both ways.
  const [px, py, ax, ay, bx, by] = [
    p[0],
    p[1] * aspect,
    a[0],
    a[1] * aspect,
    b[0],
    b[1] * aspect,
  ];
  const dx = bx - ax;
  const dy = by - ay;
  const length = dx * dx + dy * dy;
  const t =
    length === 0
      ? 0
      : Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / length));
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
}

/** The strokes the eraser at `p` touches (aspect = slide height ÷ width). */
export function strokesHit(
  strokes: Stroke[],
  p: Point,
  aspect: number,
  reach = 0.012,
): number[] {
  const hit: number[] = [];
  strokes.forEach((stroke, index) => {
    const points = stroke.points as Point[];
    const near = reach + stroke.width / 2;
    for (let i = 0; i < points.length; i++) {
      const b = points[Math.min(i + 1, points.length - 1)];
      if (distanceToSegment(p, points[i], b, aspect) <= near) {
        hit.push(index);
        return;
      }
    }
  });
  return hit;
}

export const isEmpty = (ink: Ink) =>
  ink.strokes.length === 0 && ink.notes.length === 0;
