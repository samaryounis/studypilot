import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Citation } from "@/lib/api/types";
import { CITE_HREF, markersToLinks } from "@/lib/citations";
import { CitationChip } from "./CitationChip";

/**
 * Renders an answer written in Markdown (bold, lists, tables, code) and turns
 * each [S1] marker into a clickable slide chip. Raw HTML in the answer is not
 * rendered (react-markdown escapes it), so model output cannot inject markup.
 */
export function MarkdownAnswer({ text, citations }: { text: string; citations: Citation[] }) {
  const byMarker = new Map(citations.map((c) => [c.marker, c]));

  const components: Components = {
    a({ href, children }) {
      if (href?.startsWith(CITE_HREF)) {
        const citation = byMarker.get(href.slice(CITE_HREF.length));
        return citation ? <CitationChip citation={citation} /> : null;
      }
      return (
        <a href={href} target="_blank" rel="noopener noreferrer" className="text-brand-700 underline">
          {children}
        </a>
      );
    },
    p: ({ children }) => <p className="my-2 first:mt-0 last:mb-0">{children}</p>,
    ul: ({ children }) => <ul className="my-2 list-disc space-y-1 ps-5">{children}</ul>,
    ol: ({ children }) => <ol className="my-2 list-decimal space-y-1 ps-5">{children}</ol>,
    h1: ({ children }) => <h3 className="mb-1 mt-3 font-semibold">{children}</h3>,
    h2: ({ children }) => <h3 className="mb-1 mt-3 font-semibold">{children}</h3>,
    h3: ({ children }) => <h3 className="mb-1 mt-3 font-semibold">{children}</h3>,
    h4: ({ children }) => <h4 className="mb-1 mt-2 font-medium">{children}</h4>,
    strong: ({ children }) => <strong className="font-semibold text-stone-900">{children}</strong>,
    blockquote: ({ children }) => (
      <blockquote className="my-2 border-s-4 border-brand-100 ps-3 text-stone-600">{children}</blockquote>
    ),
    pre: ({ children }) => (
      <pre dir="ltr" className="my-2 overflow-x-auto rounded-lg bg-stone-900 p-3 text-xs text-stone-100">
        {children}
      </pre>
    ),
    code: ({ className, children }) =>
      className ? (
        <code className={className}>{children}</code>
      ) : (
        <code dir="ltr" className="rounded bg-stone-100 px-1 py-px text-[0.85em]">
          {children}
        </code>
      ),
    table: ({ children }) => (
      <div className="my-2 overflow-x-auto">
        <table className="w-full border-collapse text-xs">{children}</table>
      </div>
    ),
    th: ({ children }) => (
      <th className="border border-stone-200 bg-stone-50 px-2 py-1 text-start font-semibold">
        {children}
      </th>
    ),
    td: ({ children }) => <td className="border border-stone-200 px-2 py-1 align-top">{children}</td>,
  };

  return (
    <div dir="auto" className="leading-relaxed">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {markersToLinks(text, citations)}
      </ReactMarkdown>
    </div>
  );
}
