import { apiFetch, json } from "./client";
import type { Exam, PaperExamCreate, PastPaper } from "./types";

export const listPastPapers = (courseId: string) =>
  apiFetch<PastPaper[]>(`/courses/${courseId}/past-papers`);

/** The pages of one old exam: a PDF, or a photo per page (or both). */
export function uploadPastPaper(courseId: string, files: File[]) {
  const form = new FormData();
  for (const file of files) form.append("files", file);
  return apiFetch<PastPaper>(`/courses/${courseId}/past-papers`, {
    method: "POST",
    body: form,
  });
}

/** Read it again after a failure, or look again for ideas that weren't in
 * the files (after uploading the lecture they're in). */
export const retryPastPaper = (paperId: string) =>
  apiFetch<PastPaper>(`/past-papers/${paperId}/retry`, { method: "POST" });

export const deletePastPaper = (paperId: string) =>
  apiFetch<void>(`/past-papers/${paperId}`, { method: "DELETE" });

/** A timed exam like the paper: its questions' kinds, in its order. */
export const startPaperExam = (paperId: string, body: PaperExamCreate) =>
  apiFetch<Exam>(`/past-papers/${paperId}/exams`, {
    method: "POST",
    body: json(body),
  });
