import { apiFetch, json } from "./client";
import type { Course, CourseCreate, CourseDetail } from "./types";

export const listCourses = () => apiFetch<Course[]>("/courses");

export const getCourse = (courseId: string) => apiFetch<CourseDetail>(`/courses/${courseId}`);

export const createCourse = (body: CourseCreate) =>
  apiFetch<Course>("/courses", { method: "POST", body: json(body) });
