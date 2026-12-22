import { describe, expect, it } from "vitest";
import { daysUntil, dueLabel, fromIso, toIso, urgency } from "@/lib/when";

const NOW = new Date(2026, 11, 22, 10, 0); // Tue 22 Dec, 10:00 local
const at = (day: number, h = 0, m = 0) =>
  new Date(2026, 11, day, h, m).toISOString();

describe("due labels", () => {
  it("counts days on the calendar, not 24-hour blocks", () => {
    expect(daysUntil(at(23, 1), NOW)).toBe(1); // only 15 hours away, but tomorrow
    expect(daysUntil(at(21, 23), NOW)).toBe(-1);
  });

  it("reads like a person would say it", () => {
    expect(dueLabel(at(22, 14, 30), false, NOW)).toBe("Today at 2:30 PM");
    expect(dueLabel(at(23), true, NOW)).toBe("Tomorrow");
    expect(dueLabel(at(25, 9), false, NOW)).toBe("In 3 days (Fri at 9:00 AM)");
    expect(dueLabel(at(20), true, NOW)).toBe("2 days ago");
    expect(dueLabel(new Date(2027, 0, 8).toISOString(), true, NOW)).toBe(
      "Fri, Jan 8",
    );
  });

  it("knows what is overdue and what is soon", () => {
    expect(urgency(at(22, 9), false, NOW)).toBe("overdue"); // an hour ago
    expect(urgency(at(22), true, NOW)).toBe("soon"); // all day today: not over yet
    expect(urgency(at(24, 12), false, NOW)).toBe("soon");
    expect(urgency(at(28), true, NOW)).toBe("later");
  });
});

describe("form values", () => {
  it("round-trips a date and time", () => {
    const iso = toIso("2026-12-24", "14:30");
    expect(fromIso(iso, false)).toEqual({ date: "2026-12-24", clock: "14:30" });
    expect(fromIso(toIso("2026-12-24", ""), true)).toEqual({
      date: "2026-12-24",
      clock: "",
    });
  });
});
