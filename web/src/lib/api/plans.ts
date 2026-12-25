import { apiFetch, json } from "./client";
import type {
  PlanCreate,
  PlanItem,
  PlanItemUpdate,
  PlanRegenerate,
  StudyPlan,
  TodayPlan,
} from "./types";

/** The course's plan, or null when it has none yet. */
export const getActivePlan = (courseId: string) =>
  apiFetch<StudyPlan | null>(
    `/study-plans/active?course_id=${encodeURIComponent(courseId)}`,
  );

/** Today's items of every course's plan, for the home page. */
export const getTodayPlans = () => apiFetch<TodayPlan[]>("/study-plans/today");

/** A new plan for the course; the one it had is replaced. */
export const createPlan = (body: PlanCreate) =>
  apiFetch<StudyPlan>("/study-plans", { method: "POST", body: json(body) });

/** Tick or untick an item, or move it to another day. */
export const updatePlanItem = (itemId: string, body: PlanItemUpdate) =>
  apiFetch<PlanItem>(`/study-plans/items/${itemId}`, {
    method: "PATCH",
    body: json(body),
  });

/** Plan everything not ticked again, from a day (today when left out). */
export const regeneratePlan = (planId: string, body: PlanRegenerate = {}) =>
  apiFetch<StudyPlan>(`/study-plans/${planId}/regenerate`, {
    method: "POST",
    body: json(body),
  });

export const deletePlan = (planId: string) =>
  apiFetch<void>(`/study-plans/${planId}`, { method: "DELETE" });
