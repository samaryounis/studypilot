import type { ChatMessage } from "@/stores/chatStore";
import { splitWithMarkers } from "@/lib/citations";
import { cn } from "@/lib/cn";
import { Badge } from "@/components/ui/Badge";
import { Spinner } from "@/components/ui/Feedback";
import { CitationChip, SourceList } from "./CitationChip";

export function MessageBubble({ message }: { message: ChatMessage }) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <p
          dir="auto"
          className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-sm bg-brand-600 px-4 py-2 text-sm text-white"
        >
          {message.text}
        </p>
      </div>
    );
  }

  return (
    <div className="flex justify-start">
      <div className="max-w-[85%] rounded-2xl rounded-bl-sm border border-stone-200 bg-white px-4 py-3 text-sm shadow-sm">
        <AssistantBody message={message} />
      </div>
    </div>
  );
}

function AssistantBody({ message }: { message: Exclude<ChatMessage, { role: "user" }> }) {
  if (message.status === "pending") {
    return (
      <span className="flex items-center gap-2 text-stone-500">
        <Spinner /> Searching your slides…
      </span>
    );
  }
  if (message.status === "error") {
    return <p className="text-rose-700">{message.error}</p>;
  }

  const { status, answer, citations, missing_info } = message.response;
  return (
    <>
      {status === "partial" && (
        <div className="mb-2">
          <Badge tone="partial">Partly in your slides</Badge>
        </div>
      )}
      <p
        dir="auto"
        className={cn("whitespace-pre-wrap leading-relaxed", status === "not_found" && "text-stone-500")}
      >
        {splitWithMarkers(answer, citations).map((part, i) =>
          part.kind === "text" ? (
            <span key={i}>{part.text}</span>
          ) : (
            <CitationChip key={i} citation={part.citation} />
          ),
        )}
      </p>
      {missing_info && <p className="mt-2 text-xs text-stone-500">Not covered: {missing_info}</p>}
      <SourceList citations={citations} />
    </>
  );
}
