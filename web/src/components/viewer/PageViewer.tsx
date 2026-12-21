"use client";

import { useRouter } from "next/navigation";
import { SlideContent } from "./SlideContent";

/** The slide page (opened from chat answers and the materials list). */
export function PageViewer({ materialId, page }: { materialId: string; page: number }) {
  const router = useRouter();

  return (
    <div className="mx-auto max-w-3xl">
      <button onClick={() => router.back()} className="text-sm text-stone-500 hover:text-stone-800">
        ← Back
      </button>
      <div className="mt-2">
        <SlideContent
          materialId={materialId}
          page={page}
          // replace, not push: "Back" then returns to where the student came from.
          onPage={(p) => router.replace(`/materials/${materialId}?page=${p}`)}
        />
      </div>
    </div>
  );
}
