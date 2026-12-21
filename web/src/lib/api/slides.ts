import { apiFetch, apiFetchBytes } from "./client";
import type { SlideNotes, SlideNotesIn, SlideView } from "./types";

export const getSlideView = (materialId: string) =>
  apiFetch<SlideView>(`/materials/${materialId}/view`);

/** The slides as a PDF (only once getSlideView says "ready"). */
export const getSlideFile = (materialId: string) =>
  apiFetchBytes(`/materials/${materialId}/file`);

export const getSlideNotes = (materialId: string) =>
  apiFetch<SlideNotes[]>(`/materials/${materialId}/notes`);

export const saveSlideNotes = (materialId: string, page: number, body: SlideNotesIn) =>
  apiFetch<void>(`/materials/${materialId}/notes/${page}`, {
    method: "PUT",
    body: JSON.stringify(body),
  });
