"use client";

import Link from "next/link";
import { useCourse } from "@/hooks/useCourses";
import { cn } from "@/lib/cn";
import { ChatPanel } from "@/components/chat/ChatPanel";
import { CourseCard } from "@/components/progress/CourseCard";
import { ReviewNext } from "@/components/progress/ReviewNext";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { MaterialsPanel } from "./MaterialsPanel";
import { QuizSetup } from "./QuizSetup";
import { RoadmapPanel } from "./RoadmapPanel";
import { GroupPanel } from "@/components/group/GroupPanel";

export type CourseTab = "materials" | "roadmap" | "ask" | "quiz" | "group";

const LABELS: Record<CourseTab, string> = {
  materials: "Materials",
  roadmap: "Roadmap",
  ask: "Ask",
  quiz: "Quiz",
  group: "Group",
};

/**
 * The course page: the course card and "Review next" on the side, the tabs
 * in a white panel. The active tab lives in the URL (?tab=ask) so Back works.
 */
export function CourseTabs({
  courseId,
  tab,
  materialId,
  from,
  to,
}: {
  courseId: string;
  tab: CourseTab;
  materialId?: string;
  from?: string; // a slide range for the quiz ("Study now" on a topic)
  to?: string;
}) {
  const course = useCourse(courseId);

  if (course.isPending) return <Loading />;
  if (course.isError) return <ErrorNote error={course.error} />;

  // The Ask tab fills the screen: the cards and tabs stay, the chat scrolls.
  const fill = tab === "ask";
  return (
    <div
      className={cn(
        // Computers: the page never scrolls. The course card and the tab row
        // stay put; only the inside of each scrolls. Phones scroll the page.
        "fill-screen-lg flex flex-col gap-4 lg:min-h-0 lg:flex-1 lg:flex-row lg:items-stretch lg:gap-6",
        fill && "fill-screen min-h-0 flex-1",
      )}
    >
      <aside className="flex shrink-0 flex-col gap-4 lg:min-h-0 lg:w-[300px] lg:overflow-y-auto">
        {/* Phones: a slim card, so the chat keeps most of the screen. */}
        <div className="lg:hidden">
          <CourseCard course={course.data} compact />
        </div>
        <div className="hidden lg:block">
          <CourseCard course={course.data} />
        </div>
        <div className={cn(fill && "hidden lg:block")}>
          <ReviewNext courseId={courseId} />
        </div>
      </aside>

      <section
        aria-label={LABELS[tab]}
        className={cn(
          // clip, not hidden: hidden would stop the tab row sticking on phones.
          "flex min-w-0 flex-1 flex-col overflow-clip rounded-card bg-white lg:min-h-0",
          fill && "min-h-0",
        )}
      >
        <nav
          className="sticky top-0 z-10 flex shrink-0 gap-[22px] border-b border-stone-100 bg-white px-6 pt-4"
          aria-label="Course sections"
        >
          {(Object.keys(LABELS) as CourseTab[]).map((t) => (
            <Link
              key={t}
              href={`/courses/${courseId}?tab=${t}`}
              aria-current={t === tab ? "page" : undefined}
              className={cn(
                "text-sm transition-colors",
                t === tab
                  ? "border-b-[3px] border-brand-500 pb-2.5 font-extrabold text-ink"
                  : "pb-3 font-semibold text-stone-500 hover:text-ink",
              )}
            >
              {LABELS[t]}
            </Link>
          ))}
        </nav>

        <div
          className={cn(
            fill
              ? "flex min-h-0 flex-1 flex-col"
              : "p-5 sm:p-6 lg:min-h-0 lg:flex-1 lg:overflow-y-auto",
          )}
        >
          {tab === "materials" && <MaterialsPanel courseId={courseId} />}
          {tab === "roadmap" && <RoadmapPanel courseId={courseId} />}
          {tab === "group" && <GroupPanel courseId={courseId} />}
          {tab === "ask" && <ChatPanel courseId={courseId} />}
          {tab === "quiz" && (
            <QuizSetup
              courseId={courseId}
              initialMaterialIds={materialId ? materialId.split(",") : []}
              initialFrom={from}
              initialTo={to}
              key={`${materialId}-${from}-${to}`}
            />
          )}
        </div>
      </section>
    </div>
  );
}
