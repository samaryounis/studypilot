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
