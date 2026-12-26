/**
 * The Settings page's rules: what changed in the profile form (and whether it
 * can be saved), the time-zone list, and saving the data download as a file.
 */

import type { Me, MeUpdate } from "@/lib/api/types";

export const NAME_MAX = 80;
export const GOAL_MAX = 1440; // minutes in a day: the server's limit too
export const DELETE_WORD = "DELETE";

/** The form's fields, as typed. */
export type ProfileDraft = { name: string; goal: string; timezone: string };

export function draftFrom(
  me: Pick<Me, "display_name" | "daily_goal_minutes" | "timezone">,
): ProfileDraft {
  return {
    name: me.display_name,
    goal: String(me.daily_goal_minutes),
    timezone: me.timezone,
  };
}

/** The fields to send (only those that differ), or the first problem to fix. */
export function profileChanges(
  saved: Pick<Me, "display_name" | "daily_goal_minutes" | "timezone">,
  draft: ProfileDraft,
): { changes: MeUpdate; error: string | null } {
  const changes: MeUpdate = {};
  const name = draft.name.trim();
  if (!name) return { changes, error: "Enter your name." };
  if (name.length > NAME_MAX)
    return {
      changes,
      error: `Use at most ${NAME_MAX} characters for your name.`,
    };
  const goal = Number(draft.goal);
  if (
    draft.goal.trim() === "" ||
    !Number.isInteger(goal) ||
    goal < 0 ||
    goal > GOAL_MAX
  ) {
    return {
      changes,
      error: `Pick a daily goal from 0 to ${GOAL_MAX} minutes.`,
    };
  }
  if (name !== saved.display_name) changes.display_name = name;
  if (goal !== saved.daily_goal_minutes) changes.daily_goal_minutes = goal;
  if (draft.timezone !== saved.timezone) changes.timezone = draft.timezone;
  return { changes, error: null };
}

/** This device's time zone, e.g. "Africa/Cairo". */
export function deviceTimeZone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone;
}

// Only if the browser can't list its zones.
const FALLBACK_ZONES = [
  "Africa/Cairo",
  "Asia/Dubai",
  "Asia/Riyadh",
  "Europe/London",
  "UTC",
];

/** Every time zone the browser knows, sorted, always with the given ones. */
export function timeZoneList(...always: string[]): string[] {
  const known =
    typeof Intl.supportedValuesOf === "function"
      ? Intl.supportedValuesOf("timeZone")
      : [];
  const zones = new Set(known.length ? known : FALLBACK_ZONES);
  for (const zone of always) if (zone) zones.add(zone);
  return [...zones].sort();
}

/** "Africa/Cairo (GMT+2)": the zone and its offset from UTC right now. */
export function zoneLabel(zone: string, now = new Date()): string {
  let offset = "";
  try {
    offset =
      new Intl.DateTimeFormat("en", {
        timeZone: zone,
        timeZoneName: "shortOffset",
      })
        .formatToParts(now)
        .find((part) => part.type === "timeZoneName")?.value ?? "";
  } catch {
    // a zone this browser doesn't know: the name alone
  }
  const name = zone.replaceAll("_", " ");
  return offset ? `${name} (${offset})` : name;
}

/** "studypilot-data-2026-12-26.json", from the export's time (UTC). */
export function exportFileName(exportedAt: string): string {
  return `studypilot-data-${exportedAt.slice(0, 10)}.json`;
}

/** Save data as a JSON file in the browser's downloads. */
export function saveJson(data: unknown, fileName: string): void {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// The sign-in page says the account is gone (the session ends right after).
// Kept for this tab until someone signs in again.
const DELETED_KEY = "studypilot:account-deleted";

export function markAccountDeleted(): void {
  try {
    sessionStorage.setItem(DELETED_KEY, "1");
  } catch {
    // private mode: the note is skipped
  }
}

export function accountWasDeleted(): boolean {
  try {
    return sessionStorage.getItem(DELETED_KEY) === "1";
  } catch {
    return false;
  }
}

export function forgetAccountDeleted(): void {
  try {
    sessionStorage.removeItem(DELETED_KEY);
  } catch {
    // nothing to forget
  }
}
