"use client";

import { useEffect, useRef, useState } from "react";
import { SlideContent } from "@/components/viewer/SlideContent";
import { Loading } from "@/components/ui/Feedback";
import { PdfPicture } from "./SlideSheet";
import { useSlidePdf } from "./useSlidePdf";

/** One real slide with previous/next, for the slide window (chat sources,
 * quiz review). Shows the slide's text while there is no PDF yet. */
export function SlidePeek({
  materialId,
  page,
  onPage,
}: {
  materialId: string;
  page: number;
  onPage: (page: number) => void;
}) {
  const { view, pdf, textOnly, preparing } = useSlidePdf(materialId);
  const frame = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);

  useEffect(() => {
    const element = frame.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) =>
      setWidth(Math.floor(entry.contentRect.width)),
    );
    observer.observe(element);
    return () => observer.disconnect();
  }, [pdf]);

  if (textOnly) {
    return (
      <>
        {preparing && (
          <p className="mb-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">
            Getting the real slides ready (only the first time). Here is the
            text meanwhile.
          </p>
        )}
        <SlideContent materialId={materialId} page={page} onPage={onPage} />
      </>
    );
  }
  if (!pdf || !view.data) return <Loading label="Opening the slide…" />;

  const count = pdf.sizes.length;
  const shown = Math.min(Math.max(1, page), count);
  const size = pdf.sizes[shown - 1];
  return (
    <div>
      <div ref={frame} className="w-full">
        {width > 0 && (
          <div
            className="relative bg-white shadow-[0_1px_3px_rgb(0_0_0/0.15)]"
            style={{ width, height: (width * size.height) / size.width }}
          >
            <PdfPicture pdf={pdf.doc} page={shown} width={width} near />
          </div>
        )}
      </div>
      <nav
        className="mt-4 flex items-center justify-between text-sm"
        aria-label="Slides"
      >
        <button
          type="button"
          disabled={shown <= 1}
          onClick={() => onPage(shown - 1)}
          className="rounded-lg px-3 py-1.5 font-semibold text-brand-700 hover:bg-brand-50 disabled:invisible"
        >
          ← Slide {shown - 1}
        </button>
        <span className="text-stone-500">
          Slide {shown} of {count}
        </span>
        <button
          type="button"
          disabled={shown >= count}
          onClick={() => onPage(shown + 1)}
          className="rounded-lg px-3 py-1.5 font-semibold text-brand-700 hover:bg-brand-50 disabled:invisible"
        >
          Slide {shown + 1} →
        </button>
      </nav>
    </div>
  );
}
