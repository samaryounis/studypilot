"use client";

import Link from "next/link";
import { useState } from "react";
import { SlideReader } from "@/components/reader/SlideReader";
import { Button, buttonStyles } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { useHeartbeat } from "@/hooks/useHeartbeat";
import { useOpenSessions, useStudySession } from "@/hooks/useStudy";
import type { StudySession } from "@/lib/api/types";
import { isOpen, sectionCounts } from "@/lib/study";
import { SectionChecklist } from "./SectionChecklist";
import { SectionQuiz } from "./SectionQuiz";
import { StudySummary } from "./StudySummary";

type Study = ReturnType<typeof useStudySession>;

/**
 * Study Partner Mode: the course's path, one section at a time. Reading
 * shows the section's slides; "I finished this section" starts its quiz;
 * after the quiz, the next section. Slides (or the quiz) on the left, the
 * path on the right; on phones the path folds away above the slides.
 *
 * The server keeps where she is, so closing the page and coming back later
 * opens the same section.
 */
export function StudySessionView({ sessionId }: { sessionId: string }) {
  const study = useStudySession(sessionId);
  const session = study.session;
  const [pathOpen, setPathOpen] = useState(false);
  // The session page times the study (with the session's own minutes); the
  // slides and the quiz inside it don't time themselves.
  useHeartbeat(
    session?.course_id,
    Boolean(session && isOpen(session)),
    sessionId,
  );

  if (study.query.isPending)
    return <Loading label="Opening your study session…" />;
  if (study.query.isError) return <ErrorNote error={study.query.error} />;
  const s = session!;
  const current = s.current_section;
  const { done, total } = sectionCounts(s.sections);

  return (
    <div className="fill-screen -mx-4 -my-5 flex min-h-0 flex-1 flex-col sm:-mx-8 sm:-my-6 lg:flex-row">
      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        {/* Phones: where she is, and the path when she asks for it. */}
        <div className="shrink-0 border-b border-stone-200 bg-white lg:hidden">
          <button
            type="button"
            onClick={() => setPathOpen(!pathOpen)}
            aria-expanded={pathOpen}
            className="flex w-full items-center gap-3 px-4 py-2.5 text-left"
          >
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold text-stone-500">
                {isOpen(s) && current
                  ? `Section ${current.position} of ${total}`
                  : `${done} of ${total} sections done`}
              </p>
              <p dir="auto" className="truncate text-sm font-bold">
                {current ? current.title : s.course_name}
              </p>
            </div>
            <span className="shrink-0 text-sm font-semibold text-brand-700">
              {pathOpen ? "Hide path" : "Path"}
            </span>
          </button>
          {pathOpen && (
            <div className="max-h-[55dvh] overflow-y-auto border-t border-stone-100 px-4 py-3">
              <SessionPanel session={s} study={study} />
            </div>
          )}
        </div>

        {s.state === "reading" && current ? (
          <>
            <SlideReader
              key={current.id}
              materialId={current.material_id}
              startPage={current.page_from}
              topic={{ from: current.page_from, to: current.page_to }}
              inSession
            />
            <div className="shrink-0 border-t border-stone-200 bg-white px-4 py-3 lg:hidden">
              <FinishedButton session={s} study={study} />
            </div>
          </>
        ) : (
          <div className="min-h-0 flex-1 overflow-y-auto bg-stone-100/70 px-4 py-5 sm:px-8 sm:py-6">
            <div className="mx-auto max-w-2xl">
              {s.state === "quizzing" && current?.quiz_id && (
                <SectionQuiz
                  quizId={current.quiz_id}
                  title={current.title}
                  last={current.position === total}
                  onNext={() => study.advance.mutate()}
                  moving={study.advance.isPending}
                  error={study.advance.error}
                />
              )}
              {s.state === "done" && <StudySummary session={s} />}
              {s.state === "abandoned" && <Replaced session={s} />}
            </div>
          </div>
        )}
      </div>

      <aside className="hidden w-[300px] shrink-0 overflow-y-auto border-l border-stone-200 bg-white px-5 py-5 lg:block">
        <SessionPanel session={s} study={study} />
      </aside>
    </div>
  );
}

/** Where the path goes and why, the sections, and the session's buttons. */
function SessionPanel({
  session,
  study,
}: {
  session: StudySession;
  study: Study;
}) {
  const { done, total } = sectionCounts(session.sections);
  const open = isOpen(session);

  function end() {
    const ask =
      "End this session? You get a summary of what you did. To take a break instead, just leave: the session waits at this section.";
    if (window.confirm(ask)) study.end.mutate();
  }

  return (
    <div className="space-y-4">
      <div>
        <Link
          href={`/courses/${session.course_id}?tab=roadmap`}
          dir="auto"
          className="text-sm text-stone-500 hover:text-stone-800"
        >
          ← {session.course_name}
        </Link>
        {/* End session up here: visible however long the path is. */}
        <div className="mt-1 flex items-center justify-between gap-3">
          <h1 className="text-xl font-extrabold tracking-tight text-ink">
            Study session
          </h1>
          {open && (
            <Button
              variant="secondary"
              size="sm"
              className="shrink-0"
              onClick={end}
              disabled={study.end.isPending}
            >
              {study.end.isPending ? "Ending…" : "End session"}
            </Button>
          )}
        </div>
        <p className="text-sm text-stone-600">
          {done} of {total} sections done
        </p>
        <div
          className="mt-2 h-1.5 overflow-hidden rounded-full bg-stone-200"
          role="progressbar"
          aria-label="Sections done"
          aria-valuenow={done}
          aria-valuemax={total}
        >
          <div
            className="h-full rounded-full bg-brand-600 transition-all"
            style={{ width: `${total ? (done / total) * 100 : 0}%` }}
          />
        </div>
        {study.end.error ? (
          <div className="mt-2">
            <ErrorNote error={study.end.error} />
          </div>
        ) : null}
      </div>

      <div className="rounded-xl bg-brand-50 px-3.5 py-3 text-sm text-brand-900">
        <p className="font-bold">Why this order</p>
        <p dir="auto" className="mt-0.5 leading-relaxed">
          {session.why_this_order}
        </p>
      </div>

      {session.state === "reading" && (
        <div className="hidden lg:block">
          <FinishedButton session={session} study={study} />
        </div>
      )}
      {session.state === "quizzing" && (
        <p className="rounded-xl bg-stone-50 px-3.5 py-2.5 text-sm text-stone-700">
          Answer this section’s quiz, then go on to the next one.
        </p>
      )}

      <SectionChecklist
        sections={session.sections}
        currentId={open ? (session.current_section?.id ?? null) : null}
      />
    </div>
  );
}

/** "I finished this section": the section's quiz comes next. */
function FinishedButton({
  session,
  study,
}: {
  session: StudySession;
  study: Study;
}) {
  const current = session.current_section;
  if (!current) return null;
  return (
    <div className="space-y-2">
      <Button
        className="w-full"
        onClick={() => study.complete.mutate(current.id)}
        disabled={study.complete.isPending}
      >
        {study.complete.isPending
          ? "Getting your quiz…"
          : "I finished this section"}
      </Button>
      <ErrorNote error={study.complete.error} />
    </div>
  );
}

/** A newer session in the same course took this one's place. */
function Replaced({ session }: { session: StudySession }) {
  const open = useOpenSessions();
  const newer = open.data?.find((o) => o.course_id === session.course_id);
  return (
    <Card className="text-center">
      <p className="text-lg font-extrabold">This session was replaced</p>
      <p className="mt-1 text-sm text-stone-600">
        You started a newer study session in this course. Your quiz scores from
        this one are kept.
      </p>
      <div className="mt-4 flex flex-wrap justify-center gap-2">
        {newer && (
          <Link href={`/study/${newer.id}`} className={buttonStyles({})}>
            Continue the newer session
          </Link>
        )}
        <Link
          href={`/courses/${session.course_id}?tab=roadmap`}
          className={buttonStyles({ variant: "secondary" })}
        >
          Back to the roadmap
        </Link>
      </div>
    </Card>
  );
}
