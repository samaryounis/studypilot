import { describe, expect, it } from "vitest";
import type { ExamItem, Topic } from "@/lib/api/types";
import {
  examParts,
  examScope,
  firstOpen,
  isAnswered,
  pickOption,
  suggestedMinutes,
} from "@/lib/exam";

const topic = (id: string, materialId: string, from: number, to: number) =>
  ({
    id,
    material_id: materialId,
    name: `Topic ${id}`,
    file_name: `${materialId}.pdf`,
    page_from: from,
    page_to: to,
  }) as Topic;

const item = (fields: Partial<ExamItem>) =>
  ({
    type: "mcq",
    selected_index: null,
    selected_indexes: null,
    ...fields,
  }) as ExamItem;

describe("exam parts and scope", () => {
  const parts = examParts(
    [topic("t1", "m1", 1, 4), topic("t2", "m1", 5, 9)],
    [
      { id: "m1", file_name: "m1.pdf", page_count: 9 },
      { id: "m2", file_name: "Lab.pdf", page_count: 12 },
    ],
  );

  it("lists topics in order, then files without topics", () => {
    expect(parts.map((p) => [p.kind, p.id, p.slides])).toEqual([
      ["topic", "t1", 4],
      ["topic", "t2", 5],
      ["file", "m2", 12],
    ]);
  });

  it("sends no scope when everything is ticked", () => {
    expect(examScope(parts, new Set(["t1", "t2", "m2"]))).toEqual({
      topic_ids: null,
      material_ids: null,
    });
  });

  it("sends the ticked topics and whole files otherwise", () => {
    expect(examScope(parts, new Set(["t2", "m2"]))).toEqual({
      topic_ids: ["t2"],
      material_ids: ["m2"],
    });
    expect(examScope(parts, new Set(["t1"]))).toEqual({
      topic_ids: ["t1"],
      material_ids: [],
    });
  });
});

describe("exam helpers", () => {
  it("suggests about 1.5 minutes a question, within 10 to 180", () => {
    expect(suggestedMinutes(5)).toBe(10);
    expect(suggestedMinutes(20)).toBe(30);
    expect(suggestedMinutes(25)).toBe(40);
    expect(suggestedMinutes(60)).toBe(90);
  });

  it("knows an answered question", () => {
    expect(isAnswered(item({}))).toBe(false);
    expect(isAnswered(item({ selected_index: 0 }))).toBe(true);
    expect(isAnswered(item({ type: "multi", selected_indexes: [] }))).toBe(
      false,
    );
    expect(isAnswered(item({ type: "multi", selected_indexes: [2] }))).toBe(
      true,
    );
  });

  it("opens at the first question not answered yet", () => {
    expect(firstOpen([item({ selected_index: 1 }), item({}), item({})])).toBe(
      1,
    );
    expect(firstOpen([item({ selected_index: 1 })])).toBe(0);
  });

  it("picks one option, or toggles several", () => {
    expect(pickOption(item({}), 2)).toEqual({
      selected_index: 2,
      selected_indexes: null,
    });
    expect(pickOption(item({ selected_index: 2 }), 2)).toEqual({
      selected_index: null,
      selected_indexes: null,
    });
    const multi = item({ type: "multi", selected_indexes: [3] });
    expect(pickOption(multi, 1)).toEqual({
      selected_index: null,
      selected_indexes: [1, 3],
    });
    expect(pickOption(multi, 3)).toEqual({
      selected_index: null,
      selected_indexes: null,
    });
  });
});
