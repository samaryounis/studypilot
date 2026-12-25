"use client";

import Link from "next/link";
import { Card, CardTitle } from "@/components/ui/Card";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { useWeakTopics } from "@/hooks/useStats";
import { practiceLink, weakReason } from "@/lib/stats";

/** Topics to practise, weakest first, each a click away from a quiz on it. */
export function WeakTopicsList({ courseId }: { courseId: string | null }) {
  const weak = useWeakTopics(courseId);
  return (
    <Card className="min-w-0">
      <CardTitle>Practice next</CardTitle>
      <p className="mt-0.5 text-xs text-stone-500">
        Topics under 60% mastery, or with 2 or more mistakes in the last 2
        weeks.
      </p>
      <div className={weak.isPlaceholderData ? "mt-4 opacity-60" : "mt-4"}>
        {weak.isError ? (
          <ErrorNote error={weak.error} />
        ) : !weak.data ? (
          <Loading />
        ) : weak.data.length === 0 ? (
          <p className="py-4 text-sm text-stone-500">
            Nothing to worry about right now. Keep quizzing and weak spots will
            show up here.
          </p>
        ) : (
          <ul className="divide-y divide-stone-100">
            {weak.data.map((t) => (
              <li
                key={t.topic_id}
                className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-3"
              >
                <div className="min-w-0">
                  <p
                    className="truncate text-sm font-bold text-ink"
                    title={t.name}
                  >
                    {t.name}
                  </p>
                  <p className="text-xs text-stone-500">
                    {courseId ? "" : `${t.course_name} · `}
                    {weakReason(t)}
                  </p>
                </div>
                <Link
                  href={practiceLink(t)}
                  className="shrink-0 rounded-[12px] bg-brand-500 px-3.5 py-1.5 text-sm font-bold text-white hover:bg-brand-700"
                >
                  Practice now
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}
