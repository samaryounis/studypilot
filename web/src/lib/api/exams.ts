import { apiFetch, json } from "./client";
import type {
  Exam,
  ExamAnswerSave,
  ExamCreate,
  ExamHistoryItem,
} from "./types";

export const createExam = (body: ExamCreate) =>
  apiFetch<Exam>("/exams", { method: "POST", body: json(body) });

export const listExams = (courseId: string) =>
  apiFetch<ExamHistoryItem[]>(
    `/exams?course_id=${encodeURIComponent(courseId)}`,
  );

/** The exam as it stands; once graded, with every result. */
export const getExam = (examId: string) => apiFetch<Exam>(`/exams/${examId}`);

/** Autosave of one question: its whole state (answer and flag). */
export const saveExamAnswer = (
  examId: string,
  itemId: string,
  body: ExamAnswerSave,
) =>
  apiFetch<void>(`/exams/${examId}/items/${itemId}`, {
    method: "PUT",
    body: json(body),
  });

export const submitExam = (examId: string) =>
  apiFetch<Exam>(`/exams/${examId}/submit`, { method: "POST" });
