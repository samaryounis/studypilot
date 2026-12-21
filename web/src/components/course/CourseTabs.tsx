"use client";

import Link from "next/link";
import { useCourse } from "@/hooks/useCourses";
import { cn } from "@/lib/cn";
import { ChatPanel } from "@/components/chat/ChatPanel";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { MaterialsPanel } from "./MaterialsPanel";
import { QuizSetup } from "./QuizSetup";

export type CourseTab = "materials" | "ask" | "quiz";

const LABELS: Record<CourseTab, string> = { materials: "Materials", ask: "Ask", quiz: "Quiz" };

/** The course page. The active tab lives in the URL (?tab=ask) so Back works. */
export function CourseTabs({
  courseId,
  tab,
  materialId,
}: {
  courseId: string;
  tab: CourseTab;
  materialId?: string;
}) {
  const course = useCourse(courseId);

  if (course.isPending) return <Loading />;
  if (course.isError) return <ErrorNote error={course.error} />;

  // The Ask tab fills the screen: the title and tabs stay, the chat scrolls.
  const fill = tab === "ask";
  return (
    <div className={cn("flex flex-col", fill && "fill-screen min-h-0 flex-1")}>
      <Link href="/" className="text-sm text-stone-500 hover:text-stone-800">
        ← Courses
      </Link>
      <h1 className="mt-1 text-2xl font-semibold tracking-tight">{course.data.name}</h1>
      {course.data.code && <p className="text-sm text-stone-500">{course.data.code}</p>}

      <nav className="mt-6 flex gap-1 border-b border-stone-200" aria-label="Course sections">
        {(Object.keys(LABELS) as CourseTab[]).map((t) => (
          <Link
            key={t}
            href={`/courses/${courseId}?tab=${t}`}
            aria-current={t === tab ? "page" : undefined}
            className={cn(
              "-mb-px border-b-2 px-4 py-2 text-sm font-medium transition-colors",
              t === tab
                ? "border-brand-600 text-brand-700"
                : "border-transparent text-stone-500 hover:text-stone-800",
            )}
          >
            {LABELS[t]}
          </Link>
        ))}
      </nav>

      <div className={cn("pt-6", fill && "flex min-h-0 flex-1 flex-col")}>
        {tab === "materials" && <MaterialsPanel courseId={courseId} />}
        {tab === "ask" && <ChatPanel courseId={courseId} />}
        {tab === "quiz" && (
          <QuizSetup
            courseId={courseId}
            initialMaterialIds={materialId ? materialId.split(",") : []}
          />
        )}
      </div>
    </div>
  );
}
