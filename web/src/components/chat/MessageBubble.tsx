import type { ChatMessage } from "@/stores/chatStore";
import { cn } from "@/lib/cn";
import { Badge } from "@/components/ui/Badge";
import { Spinner } from "@/components/ui/Feedback";
import { SlideLinks, SourceList } from "./SourceList";
import { MarkdownAnswer } from "./MarkdownAnswer";
import { PlannerActions } from "./PlannerActions";
import { StudyAction } from "./StudyAction";

export function MessageBubble({ message }: { message: ChatMessage }) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <p
          dir="auto"
          className="max-w-[85%] whitespace-pre-wrap rounded-[18px_18px_4px_18px] bg-ink px-4 py-3 text-sm text-white sm:max-w-[75%]"
        >
          {message.text}
        </p>
      </div>
    );
  }

  return (
    <div className="flex justify-start">
      <div className="max-w-[94%] rounded-[18px_18px_18px_4px] bg-stone-50 px-[18px] py-4 text-sm leading-[1.65] sm:max-w-[88%]">
        <AssistantBody message={message} />
      </div>
    </div>
  );
}

function AssistantBody({
  message,
}: {
  message: Exclude<ChatMessage, { role: "user" }>;
}) {
  if (message.status === "pending") {
    return (
      <span className="flex items-center gap-2 text-stone-500">
        <Spinner /> Searching your slides…
      </span>
    );
  }
  if (message.status === "streaming") {
    // The sources come with the saved reply, which replaces this preview.
    return <MarkdownAnswer text={message.text} />;
  }
  if (message.status === "error") {
    return <p className="text-rose-700">{message.error}</p>;
  }

  const { status, answer, citations, missing_info, actions } = message.response;
  if (status === "planner") {
    return (
      <>
        <MarkdownAnswer text={answer} />
        <PlannerActions actions={actions} />
      </>
    );
  }
  if (status === "study") {
    return (
      <>
        <MarkdownAnswer text={answer} />
        <StudyAction actions={actions} />
      </>
    );
  }
  if (status === "slides") {
    // Written by code around a search: a sentence, then the slides found.
    return (
      <>
        <p
          dir="auto"
          className={cn(
            "whitespace-pre-wrap leading-relaxed",
            citations.length === 0 && "text-stone-500",
          )}
        >
          {answer}
        </p>
        <SlideLinks citations={citations} />
      </>
    );
  }
  return (
    <>
      {status === "partial" && (
        <div className="mb-2">
          <Badge tone="partial">Partly in your slides</Badge>
        </div>
      )}
      {status === "not_found" || status === "chat" ? (
        <p
          dir="auto"
          className={cn(
            "whitespace-pre-wrap leading-relaxed",
            status === "not_found" && "text-stone-500",
          )}
        >
          {answer}
        </p>
      ) : (
        <MarkdownAnswer text={answer} />
      )}
      {missing_info && (
        <p className="mt-2 text-xs text-stone-500">
          Not covered: {missing_info}
        </p>
      )}
      <SourceList citations={citations} />
    </>
  );
}
