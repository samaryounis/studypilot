import { describe, expect, it } from "vitest";
import type { Citation } from "@/lib/api/types";
import { splitWithMarkers, stripMarkers, uniqueSources } from "@/lib/citations";

const cite = (marker: string, page = 1): Citation => ({
  marker,
  material_id: "00000000-0000-0000-0000-000000000001",
  file_name: "Lecture_4.pdf",
  page_start: page,
  page_end: page,
  snippet: "…",
  viewer_url: `/materials/00000000-0000-0000-0000-000000000001?page=${page}`,
});

describe("splitWithMarkers", () => {
  it("returns plain text untouched", () => {
    expect(splitWithMarkers("No markers here.", [])).toEqual([
      { kind: "text", text: "No markers here." },
    ]);
  });

  it("turns markers into citation parts in order", () => {
    const parts = splitWithMarkers("Stable [S1] and fast [S2].", [cite("S1", 3), cite("S2", 7)]);
    expect(parts.map((p) => (p.kind === "text" ? p.text : p.citation.marker))).toEqual([
      "Stable ",
      "S1",
      " and fast ",
      "S2",
      ".",
    ]);
  });

  it("handles adjacent markers and a marker at the start", () => {
    const parts = splitWithMarkers("[S1][S2] end", [cite("S1"), cite("S2")]);
    expect(parts.map((p) => p.kind)).toEqual(["citation", "citation", "text"]);
  });

  it("drops markers without a citation and joins the text around them", () => {
    expect(splitWithMarkers("A [S9] B", [])).toEqual([{ kind: "text", text: "A  B" }]);
  });

  it("ignores things that only look like markers", () => {
    expect(splitWithMarkers("array[S] and [s1]", [])).toEqual([
      { kind: "text", text: "array[S] and [s1]" },
    ]);
  });
});

describe("stripMarkers", () => {
  it("removes markers and the space before them", () => {
    expect(stripMarkers("**Stable** [S1], fast [S2][S9].\n- item [S3]")).toBe(
      "**Stable**, fast.\n- item",
    );
  });
  it("hides a marker still being written", () => {
    expect(stripMarkers("Merge sort is stable [S")).toBe("Merge sort is stable");
    expect(stripMarkers("Merge sort is stable [")).toBe("Merge sort is stable");
  });
});

describe("uniqueSources", () => {
  it("lists each slide once, in cited order", () => {
    const a = { ...cite("S1"), page_start: 14, page_end: 14 };
    const b = { ...cite("S2"), page_start: 14, page_end: 14 };
    const c = { ...cite("S3"), page_start: 9, page_end: 10 };
    expect(uniqueSources([a, b, c]).map((x) => x.marker)).toEqual(["S1", "S3"]);
  });
});
