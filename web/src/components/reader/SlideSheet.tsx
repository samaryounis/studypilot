"use client";

import type { PDFDocumentProxy } from "pdfjs-dist";
import { useEffect, useRef, useState } from "react";
import { useMaterialPage } from "@/hooks/useMaterials";
import type { SlideNote } from "@/lib/api/types";
import { InkLayer } from "./InkLayer";
import type { Ink, Point, Tool } from "./ink";
import { drawPage } from "./pdf";

type Props = {
  page: number;
  width: number;
  /** Height ÷ width of this page (a 16:9 slide is 0.5625). */
  aspect: number;
  pdf: PDFDocumentProxy | null;
  materialId: string;
  scrollBox: HTMLElement | null;
  ink: Ink;
  tool: Tool;
  color: string;
  onInk: (page: number, next: Ink) => void;
  onQuickTools: (
    page: number,
    at: Point,
    box: DOMRect,
    event: React.MouseEvent,
  ) => void;
  newNote: SlideNote | null;
  onWrite: (page: number, at: Point) => void;
  onNewNoteDone: (page: number, text: string) => void;
  register: (page: number, element: HTMLElement | null) => void;
  /** The student's flashcards from this slide. */
  cardCount: number;
  onCards: (page: number) => void;
};

/**
 * One slide: the real slide drawn from the PDF (or its text, when there is
 * no PDF yet), with the student's drawings on top. Drawn only while near the
 * screen, and dropped when far, so a 60-slide file stays light on a phone.
 */
export function SlideSheet(props: Props) {
  const { page, width, aspect, pdf, scrollBox, register } = props;
  const sheet = useRef<HTMLDivElement>(null);
  const [near, setNear] = useState(false);

  useEffect(() => {
    const element = sheet.current;
    if (!element || !scrollBox) return;
    const observer = new IntersectionObserver(
      ([entry]) => setNear(entry.isIntersecting),
      {
        root: scrollBox,
        rootMargin: "150% 0px",
      },
    );
    observer.observe(element);
    return () => observer.disconnect();
  }, [scrollBox]);

  return (
    <div
      ref={(element) => {
        sheet.current = element;
        register(page, element);
      }}
      data-page={page}
      className="relative mx-auto bg-white shadow-[0_1px_3px_rgb(0_0_0/0.12),0_1px_2px_rgb(0_0_0/0.08)]"
      style={
        pdf
          ? { width, height: width * aspect }
          : { width, minHeight: width * aspect }
      }
      aria-label={`Slide ${page}`}
    >
      {pdf ? (
        <PdfPicture pdf={pdf} page={page} width={width} near={near} />
      ) : (
        near && (
          <TextSlide materialId={props.materialId} page={page} width={width} />
        )
      )}
      {near && (
        <InkLayer
          ink={props.ink}
          tool={props.tool}
          color={props.color}
          onChange={(next) => props.onInk(page, next)}
          onQuickTools={(at, box, event) =>
            props.onQuickTools(page, at, box, event)
          }
          newNote={props.newNote}
          onWrite={(at) => props.onWrite(page, at)}
          onNewNoteDone={(text) => props.onNewNoteDone(page, text)}
        />
      )}
      {props.cardCount > 0 && (
        <button
          type="button"
          onClick={() => props.onCards(page)}
          className="absolute -top-2.5 right-3 z-10 rounded-full bg-brand-600 px-2 py-0.5 text-xs font-bold text-white shadow"
          title="Your flashcards from this slide"
        >
          🃏 {props.cardCount}
        </button>
      )}
    </div>
  );
}

export function PdfPicture({
  pdf,
  page,
  width,
  near,
}: {
  pdf: PDFDocumentProxy;
  page: number;
  width: number;
  near: boolean;
}) {
  const holder = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = holder.current;
    if (!element) return;
    if (!near) {
      element.replaceChildren(); // frees the picture's memory
      return;
    }
    // Waits a moment while zooming or resizing, then draws once.
    let job: ReturnType<typeof drawPage> | null = null;
    const timer = setTimeout(() => {
      job = drawPage(pdf, page, width);
      job.done.then((canvas) => {
        if (!canvas) return;
        canvas.className = "block h-full w-full";
        element.replaceChildren(canvas);
      });
    }, 120);
    return () => {
      clearTimeout(timer);
      job?.stop();
    };
  }, [pdf, page, width, near]);

  return (
    <>
      {/* Under the picture: seen only until the slide is drawn. */}
      <div className="absolute inset-0 flex items-center justify-center text-sm text-stone-400">
        Slide {page}
      </div>
      <div ref={holder} className="absolute inset-0" />
    </>
  );
}

/** The slide's text, laid out like a slide (until its real picture is ready). */
function TextSlide({
  materialId,
  page,
  width,
}: {
  materialId: string;
  page: number;
  width: number;
}) {
  const content = useMaterialPage(materialId, page);
  const scale = Math.max(0.75, Math.min(1.25, width / 800));
  if (!content.data) {
    return (
      <p className="p-8 text-sm text-stone-400">
        {content.isError ? "Could not load this slide." : `Slide ${page}`}
      </p>
    );
  }
  const title = content.data.title;
  return (
    <div
      className="px-[6%] py-[5%]"
      dir="auto"
      style={{ fontSize: `${scale}rem` }}
    >
      {title && (
        <h2 className="mb-[0.8em] text-[1.6em] leading-tight font-bold text-ink">
          {title}
        </h2>
      )}
      <div className="space-y-[0.7em] leading-relaxed text-stone-700">
        {content.data.chunks.map((chunk) => (
          <p key={chunk.chunk_id} className="whitespace-pre-line">
            {title && chunk.text.startsWith(title)
              ? chunk.text.slice(title.length).trimStart()
              : chunk.text}
          </p>
        ))}
      </div>
    </div>
  );
}
