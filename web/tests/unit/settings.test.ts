import { describe, expect, it } from "vitest";
import {
  draftFrom,
  exportFileName,
  accountWasDeleted,
  forgetAccountDeleted,
  markAccountDeleted,
  profileChanges,
  timeZoneList,
  zoneLabel,
} from "@/lib/settings";

const saved = {
  display_name: "Mariam",
  daily_goal_minutes: 60,
  timezone: "Africa/Cairo",
};

describe("profileChanges", () => {
  it("sends only what changed", () => {
    expect(profileChanges(saved, draftFrom(saved))).toEqual({
      changes: {},
      error: null,
    });
    const draft = {
      name: "  Mariam S. ",
      goal: "90",
      timezone: "Africa/Cairo",
    };
    expect(profileChanges(saved, draft)).toEqual({
      changes: { display_name: "Mariam S.", daily_goal_minutes: 90 },
      error: null,
    });
    expect(
      profileChanges(saved, { ...draftFrom(saved), timezone: "Asia/Riyadh" })
        .changes,
    ).toEqual({
      timezone: "Asia/Riyadh",
    });
  });

  it("says what to fix first", () => {
    expect(
      profileChanges(saved, { ...draftFrom(saved), name: "   " }).error,
    ).toBe("Enter your name.");
    expect(
      profileChanges(saved, { ...draftFrom(saved), name: "x".repeat(81) })
        .error,
    ).toMatch(/80/);
    for (const goal of ["", "-5", "1441", "30.5", "abc"]) {
      expect(
        profileChanges(saved, { ...draftFrom(saved), goal }).error,
      ).toMatch(/0 to 1440/);
    }
    expect(profileChanges(saved, { ...draftFrom(saved), goal: "0" })).toEqual({
      changes: { daily_goal_minutes: 0 },
      error: null,
    });
  });
});

describe("time zones", () => {
  it("lists the browser's zones, sorted, with the ones asked for", () => {
    const zones = timeZoneList("Africa/Cairo", "Mars/Olympus");
    expect(zones).toContain("Africa/Cairo");
    expect(zones).toContain("Mars/Olympus");
    expect(zones).toEqual([...zones].sort());
    expect(new Set(zones).size).toBe(zones.length);
  });

  it("names a zone with its offset now", () => {
    expect(zoneLabel("Africa/Cairo", new Date("2026-12-26T10:00:00Z"))).toBe(
      "Africa/Cairo (GMT+2)",
    );
    expect(
      zoneLabel("America/New_York", new Date("2026-07-01T10:00:00Z")),
    ).toBe("America/New York (GMT-4)");
    expect(zoneLabel("Mars/Olympus")).toBe("Mars/Olympus");
  });
});

describe("the data download", () => {
  it("is named after the export's day", () => {
    expect(exportFileName("2026-12-26T21:30:00Z")).toBe(
      "studypilot-data-2026-12-26.json",
    );
  });

  it("tells the sign-in page the account was deleted until someone signs in", () => {
    expect(accountWasDeleted()).toBe(false);
    markAccountDeleted();
    expect(accountWasDeleted()).toBe(true);
    expect(accountWasDeleted()).toBe(true);
    forgetAccountDeleted();
    expect(accountWasDeleted()).toBe(false);
  });
});
