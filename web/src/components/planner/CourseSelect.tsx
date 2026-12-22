"use client";

import { useCourses } from "@/hooks/useCourses";
import { Select } from "@/components/ui/Field";

/** Pick one of the student's courses, or none. */
export function CourseSelect({
  value,
  onChange,
  none = "No course",
  id,
}: {
  value: string;
  onChange: (courseId: string) => void;
  none?: string;
  id?: string;
}) {
  const courses = useCourses();
  return (
    <Select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">{none}</option>
      {courses.data?.map((c) => (
        <option key={c.id} value={c.id}>
          {c.name}
        </option>
      ))}
    </Select>
  );
}
