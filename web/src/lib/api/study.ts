import { apiFetch, json } from "./client";
import type {
  SectionComplete,
  StudySession,
  StudySessionBrief,
  StudyStart,
  StudySummary,
} from "./types";

const BASE = "/study-sessions";

/** A new path through the course; it replaces any open one in that course. */
export const startStudy = (body: StudyStart) =>
  apiFetch<StudySession>(BASE, { method: "POST", body: json(body) });

/** Sessions she can go back to, the latest first. */
export const listOpenSessions = () =>
  apiFetch<StudySessionBrief[]>(`${BASE}?status=open`);

export const getStudySession = (sessionId: string) =>
  apiFetch<StudySession>(`${BASE}/${sessionId}`);

/** "I finished this section": its quiz (none when the slides have no text). */
export const completeSection = (sessionId: string, sectionId: string) =>
  apiFetch<SectionComplete>(
    `${BASE}/${sessionId}/sections/${sectionId}/complete`,
    { method: "POST" },
  );

/** After the section quiz: the next section, or the end of the path. */
export const advanceSession = (sessionId: string) =>
  apiFetch<StudySession>(`${BASE}/${sessionId}/advance`, { method: "POST" });

export const endSession = (sessionId: string) =>
  apiFetch<StudySummary>(`${BASE}/${sessionId}/end`, { method: "POST" });
