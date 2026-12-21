"use client";

import { useMaterialPage } from "@/hooks/useMaterials";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { ErrorNote, Loading } from "@/components/ui/Feedback";

/**
 * One slide's text (what answers and quiz questions are built from), with
 * previous/next. Used by the slide page and by the slide window in quizzes.
 * Rendering the real slide image needs a signed file URL, which comes later.
 */
export function SlideContent({
  materialId,
  page,
  onPage,
}: {
  materialId: string;
  page: number;
  onPage: (page: number) => void;
}) {
  const content = useMaterialPage(materialId, page);

  return (
    <>
      {content.isPending && <Loading />}
      <ErrorNote error={content.error} />

      {content.data && (
        <>
          <div className="flex items-baseline justify-between gap-4">
            <h2 className="text-xl font-semibold tracking-tight">
              {content.data.title ?? `Slide ${page}`}
            </h2>
            <span className="shrink-0 text-sm text-stone-500">Slide {page}</span>
          </div>

          <div className="mt-4 space-y-3">
            {content.data.chunks.length === 0 && (
              <Card className="text-sm text-stone-500">
                No text on this slide (it may be a picture or a title slide).
              </Card>
            )}
            {content.data.chunks.map((chunk) => (
              <Card key={chunk.chunk_id}>
                {chunk.source_kind === "notes" && (
                  <div className="mb-2">
                    <Badge>Speaker notes</Badge>
                  </div>
                )}
                <p dir="auto" className="whitespace-pre-wrap text-sm leading-relaxed">
                  {chunk.text}
                </p>
              </Card>
            ))}
          </div>

          <nav className="mt-6 flex justify-between" aria-label="Slides">
            {content.data.prev ? (
              <SlideButton onClick={() => onPage(content.data.prev!)}>
                ← Slide {content.data.prev}
              </SlideButton>
            ) : (
              <span />
            )}
            {content.data.next && (
              <SlideButton onClick={() => onPage(content.data.next!)}>
                Slide {content.data.next} →
              </SlideButton>
            )}
          </nav>
        </>
      )}
    </>
  );
}

function SlideButton({ onClick, children }: { onClick: () => void; children: React.ReactNode }) {
  return (
    <button type="button" onClick={onClick} className="text-sm text-brand-700 hover:underline">
      {children}
    </button>
  );
}
