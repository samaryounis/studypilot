import { apiFetch, json } from "./client";
import type { Course, CourseCreate, CourseDetail, CourseUpdate } from "./types";

export const listCourses = () => apiFetch<Course[]>("/courses");

export const getCourse = (courseId: string) => apiFetch<CourseDetail>(`/courses/${courseId}`);

export const createCourse = (body: CourseCreate) =>
  apiFetch<Course>("/courses", { method: "POST", body: json(body) });

export const renameCourse = (courseId: string, body: CourseUpdate) =>
  apiFetch<Course>(`/courses/${courseId}`, { method: "PATCH", body: json(body) });

export const deleteCourse = (courseId: string) =>
  apiFetch<void>(`/courses/${courseId}`, { method: "DELETE" });
