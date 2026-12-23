import { describe, expect, it } from "vitest";
import type { PaperSlot, PastPaper } from "@/lib/api/types";
import { isPaperBusy, paperGaps, slotState } from "@/lib/pastPapers";

const slot = (ready: boolean, missing: boolean) =>
  ({ number: "1", type: "mcq", idea: "x", ready, missing }) as PaperSlot;

const paper = (fields: Partial<PastPaper>) =>
  ({ status: "ready", busy: false, slots: [], ...fields }) as PastPaper;

describe("past papers", () => {
  it("is busy while the AI reads it, writes its questions, or tops them up", () => {
    expect(isPaperBusy(paper({ status: "reading" }))).toBe(true);
    expect(isPaperBusy(paper({ status: "writing" }))).toBe(true);
    expect(isPaperBusy(paper({ status: "ready", busy: true }))).toBe(true);
    expect(isPaperBusy(paper({ status: "ready" }))).toBe(false);
    expect(isPaperBusy(paper({ status: "failed" }))).toBe(false);
  });

  it("tells a question not in the files from one not written yet", () => {
    expect(slotState(slot(true, false))).toBe("ready");
    expect(slotState(slot(false, true))).toBe("missing");
    expect(slotState(slot(false, false))).toBe("unwritten");
    const slots = [
      slot(true, false),
      slot(false, true),
      slot(false, false),
      slot(false, false),
    ];
    expect(paperGaps(paper({ slots }))).toEqual({ missing: 1, unwritten: 2 });
  });
});
