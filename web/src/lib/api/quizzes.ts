import { apiFetch, json } from "./client";
import type { AnswerFeedback, AnswerSubmit, Quiz, QuizCreate, QuizFinish, QuizTime } from "./types";

export const createQuiz = (body: QuizCreate) =>
  apiFetch<Quiz>("/quizzes", { method: "POST", body: json(body) });

export const getQuiz = (quizId: string) => apiFetch<Quiz>(`/quizzes/${quizId}`);

export const submitAnswer = (quizId: string, body: AnswerSubmit) =>
  apiFetch<AnswerFeedback>(`/quizzes/${quizId}/answers`, { method: "POST", body: json(body) });

export const finishQuiz = (quizId: string) =>
  apiFetch<QuizFinish>(`/quizzes/${quizId}/finish`, { method: "POST" });

export const addQuizTime = (quizId: string, minutes: number) =>
  apiFetch<QuizTime>(`/quizzes/${quizId}/time`, { method: "POST", body: json({ minutes }) });
