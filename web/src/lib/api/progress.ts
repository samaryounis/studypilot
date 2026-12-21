import { apiFetch, json } from "./client";
import type { CourseProgress, Quiz, ReviewQuizCreate, Streak } from "./types";

export const getCourseProgress = (courseId: string) =>
  apiFetch<CourseProgress>(`/courses/${courseId}/progress`);

export const getStreak = () => apiFetch<Streak>("/me/streak");

export const createReviewQuiz = (body: ReviewQuizCreate) =>
  apiFetch<Quiz>("/quizzes/review", { method: "POST", body: json(body) });
