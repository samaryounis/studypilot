import { describe, expect, it } from "vitest";
import {
  addPoint,
  pathData,
  strokesHit,
  toPoint,
  type Point,
} from "@/components/reader/ink";
import type { Stroke } from "@/lib/api/types";

const box = { left: 100, top: 50, width: 400, height: 200 } as DOMRect;

describe("ink", () => {
  it("turns a pointer position into fractions of the slide, kept inside it", () => {
    expect(toPoint(300, 150, box)).toEqual([0.5, 0.5]);
    expect(toPoint(50, 400, box)).toEqual([0, 1]);
  });

  it("skips points that barely moved", () => {
    const points: Point[] = [[0.1, 0.1]];
    expect(addPoint(points, [0.1001, 0.1])).toBe(points);
    expect(addPoint(points, [0.2, 0.1])).toEqual([
      [0.1, 0.1],
      [0.2, 0.1],
    ]);
  });

  it("draws a path in the slide's size, and a tap as a dot", () => {
    expect(
      pathData(
        [
          [0, 0],
          [0.5, 1],
        ],
        1000,
        500,
      ),
    ).toBe("M 0.0 0.0 L 500.0 500.0");
    expect(pathData([[0.1, 0.2]], 1000, 500)).toBe(
      "M 100.0 100.0 L 100.0 100.0",
    );
  });

  it("erases only the strokes near the pointer", () => {
    const line = (y: number): Stroke => ({
      tool: "pen",
      color: "#000000",
      width: 0.004,
      points: [
        [0.1, y],
        [0.9, y],
      ],
    });
    const strokes = [line(0.2), line(0.8)];
    expect(strokesHit(strokes, [0.5, 0.205], 0.5)).toEqual([0]);
    expect(strokesHit(strokes, [0.5, 0.5], 0.5)).toEqual([]);
  });
});
