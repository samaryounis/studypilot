import type { Citation } from "./api/types";

export type AnswerPart =
  | { kind: "text"; text: string }
  | { kind: "citation"; citation: Citation };

const MARKER = /\[(S\d+)\]/g;

/**
 * Splits "Merge sort is stable [S1]." into text and citation parts, so the UI
 * can render each [S1] as a clickable chip. A marker with no matching citation
 * is dropped (the backend already removes those; this is a second guard).
 */
export function splitWithMarkers(text: string, citations: Citation[]): AnswerPart[] {
  const byMarker = new Map(citations.map((c) => [c.marker, c]));
  const parts: AnswerPart[] = [];
  let last = 0;
  for (const match of text.matchAll(MARKER)) {
    const index = match.index ?? 0;
    if (index > last) parts.push({ kind: "text", text: text.slice(last, index) });
    const citation = byMarker.get(match[1]);
    if (citation) parts.push({ kind: "citation", citation });
    last = index + match[0].length;
  }
  if (last < text.length) parts.push({ kind: "text", text: text.slice(last) });
  return mergeText(parts);
}

function mergeText(parts: AnswerPart[]): AnswerPart[] {
  const merged: AnswerPart[] = [];
  for (const part of parts) {
    const prev = merged[merged.length - 1];
    if (part.kind === "text" && prev?.kind === "text") prev.text += part.text;
    else merged.push(part);
  }
  return merged;
}

/**
 * The answer's text without its [S1] markers (and the space before each).
 * The markers say which source backs what; the chat lists the sources once,
 * under the answer, instead of repeating them through the text. A marker
 * still being written at the end of a streamed reply ("[S") goes too.
 */
export function stripMarkers(text: string): string {
  return text.replace(/[ \t]*\[S\d+\]/g, "").replace(/[ \t]*\[S?\d*$/, "");
}

/**
 * Each slide once: two passages from the same slide (or the same range) are
 * one source for the student. Keeps the order they were cited in.
 */
export function uniqueSources(citations: Citation[]): Citation[] {
  const seen = new Set<string>();
  return citations.filter((c) => {
    const key = `${c.material_id}:${c.page_start}-${c.page_end}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}
