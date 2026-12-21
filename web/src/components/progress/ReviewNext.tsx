"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { Citation, WeakSpot } from "@/lib/api/types";
import { useCourseProgress, useReviewQuiz } from "@/hooks/useProgress";
import { ErrorNote, Spinner } from "@/components/ui/Feedback";
import { SlideDialog } from "@/components/viewer/SlideDialog";

const MAX_REVIEW = 10; // questions in one "Quiz me on these"

/**
 * The slides whose questions you keep missing, worst first. A row opens the
 * slide; "Quiz me on these" asks the missed questions again.
 */
export function ReviewNext({ courseId }: { courseId: string }) {
  const progress = useCourseProgress(courseId);
  const review = useReviewQuiz();
  const router = useRouter();
  const [open, setOpen] = useState<Citation | null>(null);
  const data = progress.data;
  if (!data) return null;

  const empty = data.weak_spots.length === 0;
  return (
    <div className="flex flex-col gap-3 rounded-card bg-white p-5">
      <p className="text-sm font-extrabold">Review next</p>
      {empty ? (
        <p className="text-[13px] leading-relaxed text-stone-500">
          {data.answered === 0
            ? "Take a quiz: the slides you miss will show up here."
            : "Nothing to review. Every answer so far is right!"}
        </p>
      ) : (
        data.weak_spots.map((spot) => (
          <button
            key={`${spot.material_id}-${spot.page}`}
            type="button"
            onClick={() => setOpen(asCitation(spot))}
            className="flex items-center justify-between gap-3 rounded-xl bg-brand-50 px-3 py-2.5 text-start text-[13px] font-semibold transition-colors hover:bg-brand-100"
          >
            <span className="min-w-0">
              <span dir="auto" className="block truncate">
                {spot.label}
              </span>
              {spot.label !== where(spot) && (
                <span className="block truncate text-xs font-medium text-stone-500">
                  {where(spot)}
                </span>
              )}
            </span>
            <span className="shrink-0 text-brand-800">{spot.wrong} wrong</span>
          </button>
        ))
      )}
      {empty ? (
        <Link
          href={`/courses/${courseId}?tab=quiz`}
          className="mt-1 flex justify-center rounded-[14px] bg-brand-500 p-3 text-sm font-bold text-white hover:bg-brand-700"
        >
          Start a quiz
        </Link>
      ) : (
        <button
          type="button"
          disabled={review.isPending}
          onClick={() =>
            review.mutate(
              { course_id: courseId, count: Math.min(data.to_review, MAX_REVIEW) },
              { onSuccess: (quiz) => router.push(`/quizzes/${quiz.id}`) },
            )
          }
          className="mt-1 flex items-center justify-center gap-2 rounded-[14px] bg-brand-500 p-3 text-sm font-bold text-white hover:bg-brand-700 disabled:opacity-70"
        >
          {review.isPending && <Spinner />}
          {review.isPending ? "Getting your questions…" : "Quiz me on these"}
        </button>
      )}
      <ErrorNote error={review.error} />
      {open && <SlideDialog citation={open} onClose={() => setOpen(null)} />}
    </div>
  );
}

/** "Lecture_4.pdf · slide 9": where the slide is. */
function where(spot: WeakSpot): string {
  return `${spot.file_name} · slide ${spot.page}`;
}

function asCitation(spot: WeakSpot): Citation {
  return {
    marker: "",
    material_id: spot.material_id,
    file_name: spot.file_name,
    page_start: spot.page,
    page_end: spot.page,
    snippet: "",
    viewer_url: `/materials/${spot.material_id}?page=${spot.page}`,
  };
}
