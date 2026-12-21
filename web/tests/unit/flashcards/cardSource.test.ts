import { describe, expect, it } from "vitest";
import { cardSource } from "@/components/flashcards/CardsDialog";
import { slidesLabel } from "@/lib/api/review";
import type { Citation } from "@/lib/api/types";

const cite = (material_id: string, page_start: number, page_end: number): Citation => ({
  marker: "",
  material_id,
  file_name: `${material_id}.pdf`,
  page_start,
  page_end,
  snippet: "",
  viewer_url: "",
});

describe("cards from a chat answer", () => {
  it("uses the first file's cited slides, joining ranges that touch", () => {
    const source = cardSource([cite("a", 23, 24), cite("b", 2, 3), cite("a", 4, 7), cite("a", 8, 8)]);
    expect(source?.materialId).toBe("a");
    expect(source?.ranges).toEqual([
      { from: 4, to: 8 },
      { from: 23, to: 24 },
    ]);
    expect(slidesLabel(source!.ranges)).toBe("slides 4–8, 23–24");
  });

  it("has nothing to offer without citations", () => {
    expect(cardSource([])).toBeNull();
    expect(slidesLabel([{ from: 5, to: 5 }])).toBe("slide 5");
  });
});
