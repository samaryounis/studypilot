import type { EventType } from "@/lib/api/types";

export const EVENT_TYPES: { value: EventType; label: string; icon: string }[] =
  [
    { value: "quiz", label: "Quiz", icon: "📝" },
    { value: "assignment", label: "Assignment", icon: "📄" },
    { value: "project", label: "Project", icon: "🛠️" },
    { value: "exam", label: "Exam", icon: "🎓" },
    { value: "deadline", label: "Deadline", icon: "⏰" },
    { value: "other", label: "Other", icon: "📌" },
  ];

export const typeInfo = (type: EventType) =>
  EVENT_TYPES.find((t) => t.value === type) ??
  EVENT_TYPES[EVENT_TYPES.length - 1];

/** Reminder choices, as minutes before the item. For an all-day item the
 * time is midnight, so "the day before" means 8 PM the evening before. */
export function reminderChoices(
  allDay: boolean,
): { minutes: number; label: string }[] {
  if (allDay)
    return [
      { minutes: 4 * 60, label: "Evening before (8 PM)" },
      { minutes: 2 * 1440 + 4 * 60, label: "3 days before" },
      { minutes: 6 * 1440 + 4 * 60, label: "A week before" },
    ];
  return [
    { minutes: 60, label: "1 hour before" },
    { minutes: 1440, label: "1 day before" },
    { minutes: 3 * 1440, label: "3 days before" },
  ];
}

export function reminderLabel(
  minutes: number | null,
  allDay: boolean,
  remindAt: string,
): string {
  const choice = reminderChoices(allDay).find((c) => c.minutes === minutes);
  if (choice) return choice.label;
  return new Date(remindAt).toLocaleString("en", {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });
}

/** The item being edited, as the list has it now (so a reminder added in the
 * window shows at once); the copy it was opened with if it left the list. */
export function fresh<T extends { id: string }>(
  item: T | "new" | null,
  list: T[],
): T | "new" | null {
  if (item === null || item === "new") return item;
  return list.find((x) => x.id === item.id) ?? item;
}
