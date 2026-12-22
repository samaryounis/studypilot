import { useCourses } from "@/hooks/useCourses";
import { courseTone, type CourseTone } from "@/lib/courseTone";

/** Each course's colour, matching its pill in the header. */
export function useCourseTones(): (
  courseId: string | null,
) => CourseTone | null {
  const courses = useCourses();
  const order = new Map((courses.data ?? []).map((c, i) => [c.id, i]));
  return (courseId) => {
    const i = courseId ? order.get(courseId) : undefined;
    return i === undefined ? null : courseTone(i);
  };
}
