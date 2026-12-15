"use client";

import Link from "next/link";
import { useCourses } from "@/hooks/useCourses";
import { Card } from "@/components/ui/Card";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { CreateCourseForm } from "./CreateCourseForm";

export function CourseList() {
  const courses = useCourses();

  if (courses.isPending) return <Loading />;
  if (courses.isError) return <ErrorNote error={courses.error} />;

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Your courses</h1>
        <p className="mt-1 text-sm text-stone-600">
          Upload your slides, ask questions about them, and quiz yourself.
        </p>
      </div>

      {courses.data.length > 0 && (
        <ul className="grid gap-3 sm:grid-cols-2">
          {courses.data.map((course) => (
            <li key={course.id}>
              <Link href={`/courses/${course.id}`} className="block">
                <Card className="transition-colors hover:border-brand-500">
                  <p className="font-medium">{course.name}</p>
                  <p className="mt-1 text-sm text-stone-500">
                    {[course.code, course.term].filter(Boolean).join(" · ") || "No code"}
                  </p>
                </Card>
              </Link>
            </li>
          ))}
        </ul>
      )}

      <CreateCourseForm first={courses.data.length === 0} />
    </div>
  );
}
