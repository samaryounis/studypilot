"use client";

import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { useHeartbeat } from "@/hooks/useHeartbeat";
import { useSlideNotes } from "@/hooks/useSlides";
import { saveSlideNotes } from "@/lib/api/slides";
import type { SlideNote, SlideNotes } from "@/lib/api/types";
import { keys } from "@/lib/queryKeys";
import { COLORS, EMPTY_INK, type Ink, type Point, type Tool } from "./ink";
import { type OpenPdf, useSlidePdf } from "./useSlidePdf";
import { QuickTools, ReaderToolbar } from "./ReaderToolbar";
import { SlideSheet } from "./SlideSheet";
import { CardsPanel } from "@/components/flashcards/CardsPanel";
import { useFlashcards } from "@/hooks/useReview";

const ZOOMS = [0.5, 0.75, 1, 1.25, 1.5, 2] as const;
const MAX_WIDTH = 1000;
const SAVE_AFTER_MS = 800;
const TEXT_ASPECT = 9 / 16;

type SaveState = "saved" | "saving" | "failed";
type Quick = { page: number; at: Point; left: number; top: number };

/**
 * A slide file the way PDF readers and PowerPoint show it: every slide one
 * under the other, scrolled through, with a bar to jump, zoom, and draw or
 * write notes on the slides. The notes are the student's own and saved by
 * themselves.
 *
 * In a study session the reader fills its part of the session page, shows the
 * section's slides, and leaves timing to the session page.
 */
export function SlideReader({
  materialId,
  startPage,
  topic = null,
  inSession = false,
}: {
  materialId: string;
  startPage: number;
  /** Opened from a roadmap topic (or a session's section): its slides. */
  topic?: { from: number; to: number } | null;
  inSession?: boolean;
}) {
  const { view, pdf, textOnly, preparing } = useSlidePdf(materialId);
  const notes = useSlideNotes(materialId);
  const pageCount = pdf?.sizes.length ?? view.data?.page_count ?? 0;

  if (view.isPending || notes.isPending)
    return <Loading label="Opening the slides…" />;
  if (view.isError) return <ErrorNote error={view.error} />;
  if (notes.isError) return <ErrorNote error={notes.error} />;
  if (!pdf && !textOnly) return <Loading label="Opening the slides…" />;

  return (
    <Reader
      materialId={materialId}
      courseId={view.data.course_id}
      fileName={view.data.file_name}
      startPage={Math.min(startPage, Math.max(1, pageCount))}
      pageCount={pageCount}
      pdf={pdf}
      preparing={preparing}
      topic={topic}
      inSession={inSession}
      savedNotes={notes.data}
    />
  );
}

function Reader({
  materialId,
  courseId,
  fileName,
  startPage,
  pageCount,
  pdf,
  preparing,
  topic,
  inSession,
  savedNotes,
}: {
  materialId: string;
  courseId: string;
  fileName: string;
  startPage: number;
  pageCount: number;
  pdf: OpenPdf | null;
  topic: { from: number; to: number } | null;
  preparing: boolean;
  inSession: boolean;
  savedNotes: SlideNotes[];
}) {
  const queryClient = useQueryClient();
  useHeartbeat(courseId, !inSession);
  const [scrollBox, setScrollBox] = useState<HTMLDivElement | null>(null);
  const [baseWidth, setBaseWidth] = useState(0);
  const [zoom, setZoom] = useState(1);
  const [current, setCurrent] = useState(startPage);
  const [tool, setTool] = useState<Tool>("view");
  const [color, setColor] = useState<string>("#e11d48");
  const [quick, setQuick] = useState<Quick | null>(null);
  // A note being written: added to the slide once it has text.
  const [newNote, setNewNote] = useState<{
    page: number;
    note: SlideNote;
  } | null>(null);
  const [saveState, setSaveState] = useState<SaveState>("saved");
  const [cardsOpen, setCardsOpen] = useState(false);
  const cards = useFlashcards(materialId);
  const cardCounts = new Map<number, number>();
  for (const card of cards.data ?? []) {
    cardCounts.set(card.page, (cardCounts.get(card.page) ?? 0) + 1);
  }

  // ---- notes: kept here, saved a moment after each change ----
  const [ink, setInk] = useState<Record<number, Ink>>(() =>
    Object.fromEntries(
      savedNotes.map((n) => [n.page, { strokes: n.strokes, notes: n.notes }]),
    ),
  );
  const latest = useRef(ink);
  useLayoutEffect(() => {
    latest.current = ink;
  }, [ink]);
  const history = useRef<{ page: number; before: Ink }[]>([]);
  const timers = useRef(new Map<number, ReturnType<typeof setTimeout>>());
  const unsaved = useRef(new Set<number>());

  const save = useCallback(
    (page: number) => {
      timers.current.delete(page);
      const body = latest.current[page] ?? EMPTY_INK;
      saveSlideNotes(materialId, page, body)
        .then(() => {
          unsaved.current.delete(page);
          if (unsaved.current.size === 0) setSaveState("saved");
        })
        .catch(() => setSaveState("failed"));
    },
    [materialId],
  );

  const schedule = useCallback(
    (page: number) => {
      setSaveState("saving");
      unsaved.current.add(page);
      clearTimeout(timers.current.get(page));
      timers.current.set(
        page,
        setTimeout(() => save(page), SAVE_AFTER_MS),
      );
    },
    [save],
  );

  // Leaving the page saves at once what is still waiting, and the next visit
  // reads the notes again.
  useEffect(() => {
    const pending = timers.current;
    return () => {
      for (const [page, timer] of pending) {
        clearTimeout(timer);
        save(page);
      }
      void queryClient.invalidateQueries({
        queryKey: keys.slideNotes(materialId),
      });
    };
  }, [save, queryClient, materialId]);

  const changeInk = useCallback(
    (page: number, next: Ink) => {
      history.current.push({ page, before: latest.current[page] ?? EMPTY_INK });
      if (history.current.length > 100) history.current.shift();
      setInk((all) => ({ ...all, [page]: next }));
      schedule(page);
    },
    [schedule],
  );

  // ---- which slide is on screen; jumping to a slide ----
  const sheets = useRef(new Map<number, HTMLElement>());
  const register = useCallback((page: number, element: HTMLElement | null) => {
    if (element) sheets.current.set(page, element);
    else sheets.current.delete(page);
  }, []);

  const goTo = useCallback(
    (
      page: number,
      behavior: ScrollBehavior = "smooth",
      onlyIfHidden = false,
    ) => {
      const element = sheets.current.get(page);
      const box = element?.parentElement?.parentElement;
      if (!element || !box) return;
      const top = element.offsetTop - 12;
      if (
        onlyIfHidden &&
        top >= box.scrollTop &&
        top + element.offsetHeight <= box.scrollTop + box.clientHeight
      )
        return;
      box.scrollTo({ top, behavior });
    },
    [],
  );

  const undo = useCallback(() => {
    const last = history.current.pop();
    if (!last) return;
    setInk((all) => ({ ...all, [last.page]: last.before }));
    schedule(last.page);
    goTo(last.page, "smooth", true);
  }, [schedule, goTo]);

  const clearSlide = () => {
    const page = current;
    const now = ink[page];
    if (!now || (now.strokes.length === 0 && now.notes.length === 0)) return;
    if (!window.confirm(`Remove all your drawings and notes on slide ${page}?`))
      return;
    changeInk(page, EMPTY_INK);
  };

  // ---- layout: page width follows the window and the zoom ----
  useEffect(() => {
    if (!scrollBox) return;
    const observer = new ResizeObserver(([entry]) =>
      setBaseWidth(Math.min(MAX_WIDTH, entry.contentRect.width - 24)),
    );
    observer.observe(scrollBox);
    return () => observer.disconnect();
  }, [scrollBox]);
  const width = Math.max(200, Math.round(baseWidth * zoom));

  useEffect(() => {
    if (!scrollBox) return;
    const onScroll = () => {
      // The slide crossing the line a third of the way down the screen.
      const line = scrollBox.scrollTop + scrollBox.clientHeight / 3;
      let page = 1;
      for (const [n, element] of sheets.current) {
        if (element.offsetTop <= line && n > page) page = n;
      }
      setCurrent(page);
      setQuick(null);
    };
    scrollBox.addEventListener("scroll", onScroll, { passive: true });
    return () => scrollBox.removeEventListener("scroll", onScroll);
  }, [scrollBox]);

  // Opens at the slide asked for, and stays on the same slide when zooming.
  const placed = useRef(false);
  const currentRef = useRef(current);
  useLayoutEffect(() => {
    currentRef.current = current;
  }, [current]);
  useLayoutEffect(() => {
    if (!baseWidth) return;
    goTo(placed.current ? currentRef.current : startPage, "instant");
    placed.current = true;
  }, [baseWidth, zoom, goTo, startPage]);

  // The address shows the current slide, so a reload or a shared link opens there.
  useEffect(() => {
    const url = new URL(window.location.href);
    if (url.searchParams.get("page") === String(current)) return;
    url.searchParams.set("page", String(current));
    window.history.replaceState(window.history.state, "", url);
  }, [current]);

  const zoomBy = useCallback((step: number) => {
    setZoom((z) => {
      const i = ZOOMS.indexOf(z as (typeof ZOOMS)[number]);
      return ZOOMS[Math.max(0, Math.min(ZOOMS.length - 1, i + step))];
    });
  }, []);

  // ---- keyboard: arrows move a slide, Ctrl+Z undoes, Esc stops drawing ----
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement;
      if (target.closest("input, textarea, [contenteditable]")) return;
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
        e.preventDefault();
        undo();
      } else if (
        ["ArrowDown", "ArrowRight", "PageDown"].includes(e.key) &&
        !e.altKey
      ) {
        e.preventDefault();
        goTo(Math.min(pageCount, currentRef.current + 1));
      } else if (
        ["ArrowUp", "ArrowLeft", "PageUp"].includes(e.key) &&
        !e.altKey
      ) {
        e.preventDefault();
        goTo(Math.max(1, currentRef.current - 1));
      } else if (e.key === "Escape") {
        setTool("view");
        setQuick(null);
      } else if ((e.key === "+" || e.key === "=") && (e.ctrlKey || e.metaKey)) {
        e.preventDefault();
        zoomBy(1);
      } else if (e.key === "-" && (e.ctrlKey || e.metaKey)) {
        e.preventDefault();
        zoomBy(-1);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [undo, goTo, pageCount, zoomBy]);

  const openQuick = useCallback(
    (page: number, at: Point, _box: DOMRect, event: React.MouseEvent) => {
      const frame = scrollBox?.parentElement?.getBoundingClientRect();
      if (!frame) return;
      setQuick({
        page,
        at,
        left: event.clientX - frame.left,
        top: event.clientY - frame.top,
      });
    },
    [scrollBox],
  );
  const write = useCallback(
    (page: number, at: Point) => {
      // Yellow text would be unreadable on a white slide.
      const noteColor = color === COLORS[4] ? COLORS[0] : color;
      setNewNote({
        page,
        note: { x: at[0], y: at[1], text: "", color: noteColor },
      });
    },
    [color],
  );
  const finishNote = useCallback(
    (page: number, text: string) => {
      const note = newNote?.page === page ? newNote.note : null;
      setNewNote(null);
      if (!note || !text.trim()) return;
      const now = latest.current[page] ?? EMPTY_INK;
      changeInk(page, { ...now, notes: [...now.notes, { ...note, text }] });
    },
    [newNote, changeInk],
  );

  const pages = Array.from({ length: pageCount }, (_, i) => i + 1);

  return (
    <div
      className={
        inSession
          ? "flex min-h-0 flex-1 flex-col"
          : "fill-screen -mx-4 -my-5 flex min-h-0 flex-1 flex-col sm:-mx-8 sm:-my-6"
      }
    >
      <ReaderToolbar
        backHref={`/courses/${courseId}?tab=${inSession ? "roadmap" : "materials"}`}
        fileName={fileName}
        current={current}
        pageCount={pageCount}
        onGo={(page) => goTo(page)}
        zoom={zoom}
        canZoomOut={zoom > ZOOMS[0]}
        canZoomIn={zoom < ZOOMS[ZOOMS.length - 1]}
        onZoom={zoomBy}
        tool={tool}
        onTool={(next) => {
          setTool(next);
          setQuick(null);
        }}
        color={color}
        onColor={setColor}
        onUndo={undo}
        onClear={clearSlide}
        cardsOpen={cardsOpen}
        onCards={() => setCardsOpen((o) => !o)}
        saveState={saveState}
      />
      {topic && (
        <p className="shrink-0 border-b border-brand-100 bg-brand-50 px-4 py-1.5 text-center text-sm text-brand-800">
          This {inSession ? "section" : "topic"} is slides {topic.from}–
          {topic.to}
          {current > topic.to && (
            <button
              type="button"
              onClick={() => goTo(topic.from)}
              className="ml-2 font-semibold underline"
            >
              Back to its start
            </button>
          )}
        </p>
      )}
      {preparing && (
        <p className="shrink-0 border-b border-amber-200 bg-amber-50 px-4 py-2 text-center text-sm text-amber-900">
          Getting the real slides ready (only the first time, about half a
          minute). Here is their text meanwhile.
        </p>
      )}
      <div className="relative min-h-0 flex-1">
        <div
          ref={setScrollBox}
          className="absolute inset-0 overflow-auto bg-stone-200/70 px-3 py-3 [overflow-anchor:none]"
        >
          <div className="flex flex-col gap-4" style={{ minWidth: width }}>
            {baseWidth > 0 &&
              pages.map((page) => {
                const size = pdf?.doc && pdf.sizes[page - 1];
                return (
                  <SlideSheet
                    key={page}
                    page={page}
                    width={width}
                    aspect={size ? size.height / size.width : TEXT_ASPECT}
                    pdf={pdf?.doc ?? null}
                    materialId={materialId}
                    scrollBox={scrollBox}
                    ink={ink[page] ?? EMPTY_INK}
                    tool={tool}
                    color={color}
                    onInk={changeInk}
                    onQuickTools={openQuick}
                    newNote={newNote?.page === page ? newNote.note : null}
                    onWrite={write}
                    onNewNoteDone={finishNote}
                    register={register}
                    cardCount={cardCounts.get(page) ?? 0}
                    onCards={(n) => {
                      goTo(n, "smooth", true);
                      setCardsOpen(true);
                    }}
                  />
                );
              })}
          </div>
        </div>
        {cardsOpen && (
          <CardsPanel
            materialId={materialId}
            current={current}
            pageCount={pageCount}
            topic={topic}
            cards={cards.data ?? []}
            onClose={() => setCardsOpen(false)}
          />
        )}
        {quick && (
          <QuickTools
            left={quick.left}
            top={quick.top}
            color={color}
            onColor={setColor}
            onPick={(next) => {
              setQuick(null);
              if (next === "text") write(quick.page, quick.at);
              else setTool(next);
            }}
            onClose={() => setQuick(null)}
          />
        )}
      </div>
    </div>
  );
}
