// Exam rules the page needs, kept out of the components so they're tested.
import type { ExamItem, Topic } from "@/lib/api/types";

export const EXAM_MIN_QUESTIONS = 5;
export const EXAM_MAX_QUESTIONS = 60;
export const EXAM_MIN_MINUTES = 10;
export const EXAM_MAX_MINUTES = 180;

/** What an exam can cover: a roadmap topic, or a whole file that has no
 * topics yet. */
export type ExamPart =
  | {
      kind: "topic";
      id: string;
      name: string;
      fileName: string;
      slides: number;
    }
  | {
      kind: "file";
      id: string;
      name: string;
      fileName: string;
      slides: number;
    };

type FileInfo = { id: string; file_name: string; page_count?: number | null };

/** The parts in roadmap order, then the files without topics, grouped by
 * file name for the checklist. */
export function examParts(topics: Topic[], files: FileInfo[]): ExamPart[] {
  const parts: ExamPart[] = topics.map((t) => ({
    kind: "topic",
    id: t.id,
    name: t.name,
    fileName: t.file_name,
    slides: t.page_to - t.page_from + 1,
  }));
  const withTopics = new Set(topics.map((t) => t.material_id));
  for (const f of files) {
    if (!withTopics.has(f.id)) {
      parts.push({
        kind: "file",
        id: f.id,
        name: f.file_name,
        fileName: f.file_name,
        slides: f.page_count ?? 0,
      });
    }
  }
  return parts;
}

/** The request's scope: nothing when every part is ticked (the whole
 * course), else the ticked topics and whole files. */
export function examScope(
  parts: ExamPart[],
  ticked: Set<string>,
): { topic_ids: string[] | null; material_ids: string[] | null } {
  if (parts.every((p) => ticked.has(p.id)))
    return { topic_ids: null, material_ids: null };
  return {
    topic_ids: parts
      .filter((p) => p.kind === "topic" && ticked.has(p.id))
      .map((p) => p.id),
    material_ids: parts
      .filter((p) => p.kind === "file" && ticked.has(p.id))
      .map((p) => p.id),
  };
}

/** A sensible time for a number of questions: about 1.5 minutes each,
 * rounded up to 5 minutes, within the allowed range. */
export function suggestedMinutes(questions: number): number {
  const minutes = Math.ceil((questions * 1.5) / 5) * 5;
  return Math.min(EXAM_MAX_MINUTES, Math.max(EXAM_MIN_MINUTES, minutes));
}

export function isAnswered(
  item: Pick<ExamItem, "selected_index" | "selected_indexes">,
): boolean {
  return (
    item.selected_index != null || (item.selected_indexes?.length ?? 0) > 0
  );
}

/** Where to start when the page opens: the first question not answered yet
 * (0-based), or the first one when all are answered. */
export function firstOpen(items: ExamItem[]): number {
  const index = items.findIndex((i) => !isAnswered(i));
  return index === -1 ? 0 : index;
}

/** The new selection after clicking an option: one pick for single-answer
 * questions (clicking it again clears it), a sorted set for multiple answers. */
export function pickOption(
  item: Pick<ExamItem, "type" | "selected_index" | "selected_indexes">,
  option: number,
): { selected_index: number | null; selected_indexes: number[] | null } {
  if (item.type === "multi") {
    const now = item.selected_indexes ?? [];
    const next = now.includes(option)
      ? now.filter((i) => i !== option)
      : [...now, option].sort((a, b) => a - b);
    return {
      selected_index: null,
      selected_indexes: next.length ? next : null,
    };
  }
  return {
    selected_index: item.selected_index === option ? null : option,
    selected_indexes: null,
  };
}
