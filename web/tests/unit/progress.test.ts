import { describe, expect, it } from "vitest";
import type { Citation } from "@/lib/api/types";
import { courseTone, COURSE_TONES, shortName } from "@/lib/courseTone";
import { weekLine } from "@/components/progress/MasteryRing";
import { quizFor } from "@/components/chat/FollowUps";
import { scoreTone } from "@/components/study/ScoreRing";
import { left } from "@/hooks/useAccess";

const cite = (material_id: string, page_start: number, page_end = page_start): Citation => ({
  marker: `S${page_start}`,
  material_id,
  file_name: `${material_id}.pdf`,
  page_start,
  page_end,
  snippet: "",
  viewer_url: "",
});

describe("weekLine", () => {
  it("invites a first quiz", () => {
    expect(weekLine(null, 0)).toBe("Take a quiz to see it grow.");
  });
  it("counts answers when there is nothing to compare with", () => {
    expect(weekLine(null, 1)).toBe("From 1 question so far.");
    expect(weekLine(null, 15)).toBe("From 15 questions so far.");
  });
  it("says how mastery moved this week", () => {
    expect(weekLine(0.12, 20)).toBe("Up 12% this week.");
    expect(weekLine(-0.05, 20)).toBe("Down 5% this week.");
    expect(weekLine(0.001, 20)).toBe("Same as last week.");
  });
});

describe("course tones", () => {
  it("cycles through the palette", () => {
    expect(courseTone(0)).toBe(COURSE_TONES[0]);
    expect(courseTone(COURSE_TONES.length)).toBe(COURSE_TONES[0]);
  });
  it("shortens long names at a word", () => {
    expect(shortName("Databases")).toBe("Databases");
    expect(shortName("Algorithm Design and Analysis")).toBe("Algorithm Design and…");
  });
});

describe("quizFor", () => {
  it("needs a source", () => {
    expect(quizFor([])).toBeNull();
  });
  it("covers the cited slides of one file", () => {
    expect(quizFor([cite("a", 9), cite("a", 4, 5)])).toEqual({
      material_ids: ["a"],
      page_from: 4,
      page_to: 9,
      count: 3,
    });
  });
  it("covers the files when an answer cites several", () => {
    expect(quizFor([cite("a", 1), cite("b", 2), cite("a", 3)])).toEqual({
      material_ids: ["a", "b"],
      count: 3,
    });
  });
});

describe("scoreTone", () => {
  it("is red, amber or green by the score", () => {
    expect(scoreTone(0.13).message).toBe("Keep practicing!");
    expect(scoreTone(0.67).message).toBe("Good effort!");
    expect(scoreTone(0.8).message).toBe("Great job!");
  });
});

describe("left", () => {
  it("counts down to zero, and has no number without a limit", () => {
    expect(left(3, 30)).toBe(27);
    expect(left(31, 30)).toBe(0);
    expect(left(5, null)).toBeNull();
  });
});
