import { describe, expect, it } from "vitest";
import type { ActivityDay, WeakTopic } from "@/lib/api/types";
import { ActiveTime, IDLE_MS, MAX_BEAT_SECONDS } from "@/lib/heartbeat";
import {
  dayLevel,
  daySummary,
  heatmapWeeks,
  monthLabels,
  percent,
  practiceLink,
  rangeFor,
  shortDay,
  todayHint,
  weakReason,
} from "@/lib/stats";

const day = (over: Partial<ActivityDay> = {}): ActivityDay => ({
  date: "2026-12-03",
  minutes: 0,
  questions: 0,
  accuracy: null,
  quizzes: 0,
  reviews: 0,
  qualifying: false,
  ...over,
});

describe("active study time", () => {
  it("counts visible time until 2 minutes after the last input", () => {
    const t = new ActiveTime(0);
    t.tick(30_000, true);
    expect(t.take()).toBe(30);
    t.tick(90_000, true);
    expect(t.take()).toBe(60);
    t.tick(IDLE_MS + 30_000, true); // no input since the start: only up to 2 min
    expect(t.take()).toBe(30);
    t.tick(180_000, true);
    expect(t.take()).toBe(0);
    t.input(200_000);
    t.tick(215_000, true);
    expect(t.take()).toBe(15);
  });

  it("skips time while the page is hidden", () => {
    const t = new ActiveTime(0);
    t.tick(10_000, true); // hides after 10 s
    t.tick(70_000, false); // shows again a minute later
    t.input(70_000);
    t.tick(80_000, true);
    expect(t.take()).toBe(20);
  });

  it("keeps parts of a second for later and caps one heartbeat", () => {
    const t = new ActiveTime(0);
    t.tick(1_500, true);
    expect(t.take()).toBe(1);
    t.tick(2_000, true);
    expect(t.take()).toBe(1);
    t.input(2_000);
    t.tick(100_000, true);
    expect(t.take()).toBe(MAX_BEAT_SECONDS);
    expect(t.take()).toBe(0);
  });
});

describe("stats helpers", () => {
  it("gives ranges ending today", () => {
    expect(rangeFor(7, "2026-12-25")).toEqual({
      from: "2026-12-19",
      to: "2026-12-25",
    });
  });

  it("lays the heatmap out in weeks from Saturday", () => {
    const weeks = heatmapWeeks("2026-12-24", 2); // a Thursday
    expect(weeks[0]).toEqual([
      "2026-12-12",
      "2026-12-13",
      "2026-12-14",
      "2026-12-15",
      "2026-12-16",
      "2026-12-17",
      "2026-12-18",
    ]);
    expect(weeks[1].slice(5)).toEqual(["2026-12-24", null]); // Friday is still to come
    expect(heatmapWeeks("2026-12-19", 1)[0][0]).toBe("2026-12-19"); // a Saturday
    // Late June then July a week later: no room for both, July wins.
    expect(monthLabels(heatmapWeeks("2026-12-24")).slice(0, 6)).toEqual([
      null,
      "Jul",
      null,
      null,
      null,
      "Aug",
    ]);
    expect(monthLabels(heatmapWeeks("2027-01-08", 4))).toEqual([
      "Dec",
      null,
      null,
      "Jan",
    ]);
  });

  it("grades a day for the heatmap", () => {
    expect(dayLevel(undefined)).toBe(0);
    expect(dayLevel(day())).toBe(0);
    expect(dayLevel(day({ minutes: null, questions: 2 }))).toBe(1);
    expect(dayLevel(day({ minutes: 4 }))).toBe(1);
    expect(dayLevel(day({ qualifying: true }))).toBe(2);
  });

  it("says what a day held", () => {
    expect(daySummary(day())).toBe("Nothing");
    expect(
      daySummary(
        day({
          minutes: 75,
          questions: 12,
          accuracy: 0.8,
          quizzes: 1,
          reviews: 1,
        }),
      ),
    ).toBe("1 h 15 min · 12 answers (80%) · 1 quiz · 1 card reviewed");
    expect(percent(null)).toBe("–");
    expect(shortDay("2026-12-03", "2026-12-25")).toBe("Thu, Dec 3");
    expect(shortDay("2025-12-03", "2026-12-25")).toContain("2025");
  });

  it("says what is left to keep the streak", () => {
    const today = { minutes: 7, quizzes: 0, reviews: 4 };
    expect(todayHint(today, false, 3)).toBe(
      "To keep it going today: study 3 more min, finish a quiz, or review 6 more cards.",
    );
    expect(todayHint(today, false, 0)).toMatch(/^To start one: /);
    expect(todayHint(today, true, 3)).toBe("Done for today. See you tomorrow!");
  });

  it("links a weak topic to a quiz on its slides", () => {
    const topic: WeakTopic = {
      topic_id: "t",
      course_id: "c",
      course_name: "CS 311",
      name: "Probing",
      mastery: 0.25,
      answered: 4,
      recent_errors: 3,
      material_id: "m",
      page_from: 4,
      page_to: 9,
    };
    expect(practiceLink(topic)).toBe(
      "/courses/c?tab=quiz&material=m&from=4&to=9",
    );
    expect(weakReason(topic)).toBe(
      "Mastery 25% · 3 mistakes in the last 2 weeks",
    );
    expect(weakReason({ ...topic, mastery: null, recent_errors: 1 })).toBe(
      "1 mistake in the last 2 weeks",
    );
  });
});
