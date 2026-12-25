import { describe, expect, it } from "vitest";
import type { PlanItem, PlannerEvent, StudyPlan } from "@/lib/api/types";
import {
  addDays,
  behindText,
  canSkipToday,
  dayLabel,
  daysLeftLabel,
  donePercent,
  duration,
  examChoices,
  examDateProblem,
  itemLinks,
  itemTitle,
  kindLabel,
  lastPlanDay,
  longDay,
  readWeek,
  splitDays,
  weekDraft,
  weekTotal,
} from "@/lib/plans";

const item = (fields: Partial<PlanItem>) =>
  ({
    id: "i1",
    date: "2027-01-04",
    type: "learn",
    title: "Linked Lists",
    minutes: 30,
    done: false,
    topic_id: "t1",
    part: null,
    parts: null,
    final: false,
    material_id: "m1",
    page_from: 4,
    page_to: 9,
    ...fields,
  }) as PlanItem;

const event = (fields: Partial<PlannerEvent>) =>
  ({
    id: "e1",
    title: "Midterm",
    type: "exam",
    course_id: "c1",
    done: false,
    all_day: true,
    starts_at: new Date(2027, 0, 18).toISOString(),
    ...fields,
  }) as PlannerEvent;

describe("study plans", () => {
  it("reads plan dates as the student's own days", () => {
    expect(addDays("2027-01-30", 3)).toBe("2027-02-02");
    expect(addDays("2027-01-01", -1)).toBe("2026-12-31");
    expect(longDay("2027-01-14")).toBe("Thu, Jan 14");
    expect(dayLabel("2027-01-04", "2027-01-04")).toBe("Today");
    expect(dayLabel("2027-01-05", "2027-01-04")).toBe("Tomorrow");
    expect(dayLabel("2027-01-03", "2027-01-04")).toBe("Yesterday");
    expect(dayLabel("2027-01-14", "2027-01-04")).toBe("Thu, Jan 14");
    expect(lastPlanDay({ exam_date: "2027-03-01" })).toBe("2027-02-28");
  });

  it("counts down to the exam and writes minutes as hours", () => {
    expect(daysLeftLabel(10)).toBe("10 days left");
    expect(daysLeftLabel(1)).toBe("Exam tomorrow");
    expect(daysLeftLabel(0)).toBe("Exam today");
    expect(daysLeftLabel(-2)).toBe("Exam passed");
    expect(duration(45)).toBe("45 min");
    expect(duration(60)).toBe("1 h");
    expect(duration(150)).toBe("2 h 30 min");
  });

  it("reads the minutes for each day of the week", () => {
    const draft = weekDraft(60);
    expect(Object.keys(draft)).toEqual([
      "sat",
      "sun",
      "mon",
      "tue",
      "wed",
      "thu",
      "fri",
    ]);
    expect(readWeek({ ...draft, fri: "" })).toEqual({
      sat: 60, sun: 60, mon: 60, tue: 60, wed: 60, thu: 60, fri: 0,
    }); // prettier-ignore
    expect(weekTotal(readWeek(draft) as never)).toBe(420);
    expect(readWeek({ ...draft, mon: "1.5" })).toBe(
      "Use whole minutes from 0 to 720 for Mon.",
    );
    expect(readWeek({ ...draft, sat: "800" })).toBe(
      "Use whole minutes from 0 to 720 for Sat.",
    );
    expect(readWeek(weekDraft(0))).toBe(
      "Give at least one day some study time.",
    );
    expect(weekDraft({ sat: 30, mon: 90 } as never).mon).toBe("90");
  });

  it("checks an exam date typed in the form", () => {
    expect(examDateProblem("", "2027-01-04")).toBe("Pick the exam's date.");
    expect(examDateProblem("2027-01-04", "2027-01-04")).toBe(
      "Pick a date after today.",
    );
    expect(examDateProblem("2027-07-04", "2027-01-04")).toBe(
      "Pick a date within the next 180 days.",
    );
    expect(examDateProblem("2027-01-05", "2027-01-04")).toBeNull();
  });

  it("offers this course's coming exams and quizzes, nearest first", () => {
    const at = (day: number) => new Date(2027, 0, day, 10).toISOString();
    const events = [
      event({ id: "final", title: "Final", starts_at: at(25) }),
      event({ id: "quiz", title: "Quiz 2", type: "quiz", starts_at: at(8) }),
      event({ id: "mine", title: "Mock", course_id: null, starts_at: at(12) }),
      event({ id: "other", course_id: "c2", starts_at: at(9) }),
      event({ id: "lab", type: "deadline", starts_at: at(9) }),
      event({ id: "done", done: true, starts_at: at(10) }),
      event({ id: "today", starts_at: at(4) }),
    ];
    expect(examChoices(events, "c1", "2027-01-04")).toEqual([
      { id: "quiz", title: "Quiz 2", date: "2027-01-08" },
      { id: "mine", title: "Mock", date: "2027-01-12" },
      { id: "final", title: "Final", date: "2027-01-25" },
    ]);
  });

  it("names items and links them to the slides, a quiz or the Exam tab", () => {
    expect(itemTitle(item({ part: 2, parts: 3 }))).toBe(
      "Linked Lists (part 2 of 3)",
    );
    expect(itemTitle(item({}))).toBe("Linked Lists");
    expect(kindLabel(item({}))).toBe("Study");
    expect(kindLabel(item({ type: "review" }))).toBe("Review");
    expect(kindLabel(item({ type: "review", final: true }))).toBe(
      "Final review",
    );
    expect(kindLabel(item({ type: "mock_exam" }))).toBe("Mock exam");

    expect(itemLinks("c1", item({}))).toEqual([
      { label: "Open slides", href: "/materials/m1?page=4&to=9" },
      {
        label: "Quiz me",
        href: "/courses/c1?tab=quiz&material=m1&from=4&to=9",
      },
    ]);
    expect(itemLinks("c1", item({ type: "review" }))[0].label).toBe("Quiz me");
    expect(
      itemLinks("c1", item({ type: "mock_exam", topic_id: null })),
    ).toEqual([{ label: "Set up the exam", href: "/courses/c1?tab=exam" }]);
    expect(
      itemLinks("c1", item({ material_id: null, page_from: null })),
    ).toEqual([]);
  });

  it("splits the days around today and says how far behind she is", () => {
    const day = (date: string) => ({
      date,
      minutes: 30,
      done_minutes: 0,
      items: [],
    });
    const plan = {
      today: "2027-01-06",
      exam_date: "2027-01-08",
      total_minutes: 240,
      done_minutes: 60,
      days: [day("2027-01-04"), day("2027-01-06"), day("2027-01-07")],
    } as unknown as StudyPlan;
    const { past, today, upcoming } = splitDays(plan);
    expect(past.map((d) => d.date)).toEqual(["2027-01-04"]);
    expect(today?.date).toBe("2027-01-06");
    expect(upcoming.map((d) => d.date)).toEqual(["2027-01-07"]);
    expect(splitDays({ ...plan, today: "2027-01-05" }).today).toBeNull();

    expect(donePercent(plan)).toBe(25);
    expect(donePercent({ total_minutes: 0, done_minutes: 0 })).toBe(0);
    expect(canSkipToday(plan)).toBe(true);
    expect(canSkipToday({ ...plan, today: "2027-01-07" })).toBe(false);
    expect(behindText({ behind_items: 1, behind_minutes: 20 })).toBe(
      "1 item (20 min) from earlier days isn't ticked.",
    );
    expect(behindText({ behind_items: 3, behind_minutes: 75 })).toBe(
      "3 items (1 h 15 min) from earlier days aren't ticked.",
    );
  });
});
