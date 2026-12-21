import { describe, expect, it } from "vitest";
import {
  accessMessage,
  fileSize,
  isMaterialBusy,
  materialStatusLabel,
  pageLabel,
  percent,
  points,
  shortDate,
} from "@/lib/format";

describe("percent", () => {
  it("rounds a 0..1 score", () => {
    expect(percent(0.456)).toBe("46%");
    expect(percent(1)).toBe("100%");
    expect(percent(0)).toBe("0%");
  });
  it("clamps out-of-range values", () => {
    expect(percent(1.2)).toBe("100%");
    expect(percent(-0.1)).toBe("0%");
  });
  it("shows a dash when there is no score yet", () => {
    expect(percent(null)).toBe("–");
    expect(percent(undefined)).toBe("–");
  });
});

describe("pageLabel", () => {
  it("uses one slide when start equals end", () => {
    expect(pageLabel(4, 4)).toBe("slide 4");
    expect(pageLabel(4)).toBe("slide 4");
  });
  it("uses a range otherwise", () => {
    expect(pageLabel(4, 6)).toBe("slides 4–6");
  });
});

describe("material status", () => {
  it("labels known statuses and passes unknown ones through", () => {
    expect(materialStatusLabel("embedding")).toBe("Indexing");
    expect(materialStatusLabel("weird")).toBe("weird");
  });
  it("is busy until ready or failed", () => {
    expect(isMaterialBusy("parsing")).toBe(true);
    expect(isMaterialBusy("ready")).toBe(false);
    expect(isMaterialBusy("failed")).toBe(false);
  });
});

describe("fileSize", () => {
  it("picks a readable unit", () => {
    expect(fileSize(500)).toBe("500 B");
    expect(fileSize(2048)).toBe("2 KB");
    expect(fileSize(2.5 * 1024 * 1024)).toBe("2.5 MB");
  });
});

describe("admin helpers", () => {
  it("formats dates and missing dates", () => {
    expect(shortDate(null)).toBe("Never");
    expect(shortDate("2026-12-21T10:00:00Z")).toBe("Dec 21, 2026");
  });

  it("writes the message an admin sends", () => {
    const text = accessMessage("https://site.app", "a@b.co", "Sp-x");
    expect(text).toContain("Site: https://site.app");
    expect(text).toContain("Temporary password: Sp-x");
  });
});

describe("points", () => {
  it("adds the item scores out of the question count", () => {
    expect(points([1, 0, 1, 1], 4)).toBe("3 / 4");
    expect(points([1, 0.5, 1], 3)).toBe("2.5 / 3");
  });
  it("counts skipped questions in the total", () => {
    expect(points([1], 10)).toBe("1 / 10");
    expect(points([], 5)).toBe("0 / 5");
  });
});
