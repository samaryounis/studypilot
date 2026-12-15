import Link from "next/link";
import type { Citation } from "@/lib/api/types";
import { pageLabel } from "@/lib/format";

/** An inline [S1] marker: shows the slide number, opens that slide. */
export function CitationChip({ citation }: { citation: Citation }) {
  return (
    <Link
      href={citation.viewer_url}
      title={`${citation.file_name}, ${pageLabel(citation.page_start, citation.page_end)}`}
      className="mx-0.5 inline-flex items-center rounded-md bg-brand-100 px-1.5 py-px align-baseline text-xs font-medium text-brand-700 hover:bg-brand-500 hover:text-white"
    >
      {citation.page_start === citation.page_end
        ? `p. ${citation.page_start}`
        : `p. ${citation.page_start}–${citation.page_end}`}
    </Link>
  );
}

/** The source list under an answer: file, slide and the cited text. */
export function SourceList({ citations }: { citations: Citation[] }) {
  if (citations.length === 0) return null;
  return (
    <div className="mt-3 space-y-2 border-t border-stone-100 pt-3">
      <p className="text-xs font-medium text-stone-500">Sources</p>
      {citations.map((c) => (
        <Link
          key={c.marker}
          href={c.viewer_url}
          className="block rounded-lg border border-stone-200 px-3 py-2 hover:border-brand-500"
        >
          <p className="text-xs font-medium text-stone-700">
            {c.file_name} · {pageLabel(c.page_start, c.page_end)}
          </p>
          <p className="mt-0.5 line-clamp-2 text-xs text-stone-500">{c.snippet}</p>
        </Link>
      ))}
    </div>
  );
}
