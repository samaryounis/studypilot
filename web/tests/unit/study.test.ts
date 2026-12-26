import { describe, expect, it } from "vitest";
import { ApiError } from "@/lib/api/client";
import {
  everythingKnown,
  isOpen,
  minutesLabel,
  sectionCounts,
  slidesLabel,
} from "@/lib/study";

describe("study session helpers", () => {
  it("knows which sessions can go on", () => {
    expect(isOpen({ state: "reading" })).toBe(true);
    expect(isOpen({ state: "quizzing" })).toBe(true);
    expect(isOpen({ state: "done" })).toBe(false);
    expect(isOpen({ state: "abandoned" })).toBe(false);
  });

  it("counts completed sections", () => {
    const statuses = ["completed", "quizzing", "pending"] as const;
    expect(sectionCounts(statuses.map((status) => ({ status })))).toEqual({
      done: 1,
      total: 3,
    });
    expect(sectionCounts([])).toEqual({ done: 0, total: 0 });
  });

  it("names a section's slides", () => {
    expect(slidesLabel({ page_from: 4, page_to: 8 })).toBe("Slides 4–8");
    expect(slidesLabel({ page_from: 3, page_to: 3 })).toBe("Slide 3");
  });

  it("says the minutes plainly", () => {
    expect(minutesLabel(0)).toBe("Under a minute");
    expect(minutesLabel(1)).toBe("1 minute");
    expect(minutesLabel(25)).toBe("25 minutes");
  });

  it("spots the 'you know everything' refusal only", () => {
    const known = new ApiError(
      "validation_failed",
      "You already know every topic here well (80% or more). Pick a topic on the roadmap to study it again.",
      422,
    );
    expect(everythingKnown(known)).toBe(true);
    expect(
      everythingKnown(
        new ApiError(
          "validation_failed",
          "This course has no topics yet.",
          422,
        ),
      ),
    ).toBe(false);
    expect(everythingKnown(new Error("You already know every topic"))).toBe(
      false,
    );
  });
});
