"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMaterialPage } from "@/hooks/useMaterials";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { ErrorNote, Loading } from "@/components/ui/Feedback";

/**
 * MVP viewer: shows the text we extracted from one slide (what answers and
 * quiz questions are built from), with previous/next. Rendering the real slide
 * image needs a signed file URL, which comes later.
 */
export function PageViewer({ materialId, page }: { materialId: string; page: number }) {
  const router = useRouter();
  const content = useMaterialPage(materialId, page);
  const href = (p: number) => `/materials/${materialId}?page=${p}`;

  return (
    <div className="mx-auto max-w-3xl">
      <button onClick={() => router.back()} className="text-sm text-stone-500 hover:text-stone-800">
        ← Back
      </button>

      {content.isPending && <Loading />}
      <div className="mt-3">
        <ErrorNote error={content.error} />
      </div>

      {content.data && (
        <>
          <div className="mt-2 flex items-baseline justify-between gap-4">
            <h1 className="text-xl font-semibold tracking-tight">
              {content.data.title ?? `Slide ${page}`}
            </h1>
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
              <Link href={href(content.data.prev)} className="text-sm text-brand-600 hover:underline">
                ← Slide {content.data.prev}
              </Link>
            ) : (
              <span />
            )}
            {content.data.next && (
              <Link href={href(content.data.next)} className="text-sm text-brand-600 hover:underline">
                Slide {content.data.next} →
              </Link>
            )}
          </nav>
        </>
      )}
    </div>
  );
}
