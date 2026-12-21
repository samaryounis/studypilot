import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { stripMarkers } from "@/lib/citations";

/**
 * Renders an answer written in Markdown (bold, lists, tables, code). The [S1]
 * markers are left out: the sources are listed once, under the answer. Raw
 * HTML in the answer is not rendered (react-markdown escapes it), so model
 * output cannot inject markup.
 */
export function MarkdownAnswer({ text }: { text: string }) {
  const components: Components = {
    a({ href, children }) {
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
        {stripMarkers(text)}
      </ReactMarkdown>
    </div>
  );
}
