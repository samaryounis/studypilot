"use client";

import { useState } from "react";
import type { Topic } from "@/lib/api/types";
import { useRoadmapEdits } from "@/hooks/useRoadmap";
import { ErrorNote, Spinner } from "@/components/ui/Feedback";
import { Input, Label } from "@/components/ui/Field";

const smallButton =
  "rounded-[10px] bg-white px-2.5 py-1 text-[13px] font-semibold text-ink ring-1 ring-stone-200 hover:bg-stone-100 disabled:opacity-40";

/**
 * The class admin's view of the roadmap: rename, move up and down, merge
 * with the next topic of the same file, split in two, delete, and have the
 * AI write the topics again. Every change is saved at once.
 */
export function RoadmapEditor({
  courseId,
  topics,
  building,
}: {
  courseId: string;
  topics: Topic[];
  building: boolean;
}) {
  const edits = useRoadmapEdits(courseId);
  const busy = Object.values(edits).some((m) => m.isPending);
  const errors = Object.values(edits)
    .map((m) => m.error)
    .filter(Boolean);

  function move(index: number, by: -1 | 1) {
    const ids = topics.map((t) => t.id);
    [ids[index], ids[index + by]] = [ids[index + by], ids[index]];
    edits.reorder.mutate(ids);
  }

  function rebuild() {
    const ok = window.confirm(
      "The AI will write the topics of every file again. Your edits here are replaced, and students' “done” marks on them are cleared. Continue?",
    );
    if (ok) edits.rebuild.mutate();
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-brand-50 px-4 py-3">
        <p className="text-[13px] text-stone-700">
          Changes are saved at once, for everyone in the class.
        </p>
        <button
          type="button"
          onClick={rebuild}
          disabled={busy || building}
          className={smallButton}
        >
          {edits.rebuild.isPending || building
            ? "Rebuilding…"
            : "Rebuild with AI"}
        </button>
      </div>
      {errors.length > 0 && <ErrorNote error={errors[errors.length - 1]} />}

      <ol className="space-y-2">
        {topics.map((topic, index) => (
          <EditRow
            key={topic.id}
            topic={topic}
            next={nextInFile(topics, topic)}
            alone={
              topics.filter((t) => t.material_id === topic.material_id)
                .length === 1
            }
            busy={busy}
            first={index === 0}
            last={index === topics.length - 1}
            onMove={(by) => move(index, by)}
            edits={edits}
          />
        ))}
      </ol>
      {busy && (
        <p className="flex items-center gap-2 text-[13px] text-stone-500">
          <Spinner className="size-3" /> Saving…
        </p>
      )}
    </div>
  );
}

type Mode = "view" | "rename" | "split";

function EditRow({
  topic,
  next,
  alone,
  busy,
  first,
  last,
  onMove,
  edits,
}: {
  topic: Topic;
  next: Topic | undefined; // the topic right after it in the same file
  alone: boolean; // the only topic of its file: it can't be deleted
  busy: boolean;
  first: boolean;
  last: boolean;
  onMove: (by: -1 | 1) => void;
  edits: ReturnType<typeof useRoadmapEdits>;
}) {
  const [mode, setMode] = useState<Mode>("view");
  const [name, setName] = useState(topic.name);
  const [summary, setSummary] = useState(topic.summary);
  const [splitAt, setSplitAt] = useState("");
  const [newName, setNewName] = useState("");
  const canSplit = topic.page_to > topic.page_from;

  function saveName(event: React.FormEvent) {
    event.preventDefault();
    edits.rename.mutate(
      { topicId: topic.id, name, summary },
      { onSuccess: () => setMode("view") },
    );
  }

  function saveSplit(event: React.FormEvent) {
    event.preventDefault();
    edits.split.mutate(
      { topicId: topic.id, atPage: Number(splitAt), name: newName },
      { onSuccess: () => setMode("view") },
    );
  }

  function remove() {
    if (
      window.confirm(`Delete “${topic.name}”? Its slides will be in no topic.`)
    ) {
      edits.remove.mutate(topic.id);
    }
  }

  return (
    <li className="rounded-2xl bg-stone-50 p-3.5">
      <div className="flex items-start gap-3">
        <div className="flex shrink-0 flex-col gap-1">
          <button
            type="button"
            aria-label={`Move “${topic.name}” up`}
            disabled={busy || first}
            onClick={() => onMove(-1)}
            className={smallButton}
          >
            ↑
          </button>
          <button
            type="button"
            aria-label={`Move “${topic.name}” down`}
            disabled={busy || last}
            onClick={() => onMove(1)}
            className={smallButton}
          >
            ↓
          </button>
        </div>

        <div className="min-w-0 flex-1 space-y-2">
          {mode === "rename" ? (
            <form onSubmit={saveName} className="space-y-2">
              <Input
                aria-label="Topic name"
                value={name}
                maxLength={120}
                onChange={(e) => setName(e.target.value)}
                dir="auto"
                autoFocus
              />
              <Input
                aria-label="One-line summary"
                value={summary}
                maxLength={400}
                placeholder="One-line summary (optional)"
                onChange={(e) => setSummary(e.target.value)}
                dir="auto"
              />
              <div className="flex gap-2">
                <button
                  type="submit"
                  disabled={busy || !name.trim()}
                  className={smallButton}
                >
                  Save
                </button>
                <button
                  type="button"
                  onClick={() => setMode("view")}
                  className={smallButton}
                >
                  Cancel
                </button>
              </div>
            </form>
          ) : (
            <div>
              <p dir="auto" className="font-bold">
                {topic.position}. {topic.name}
              </p>
              <p className="text-xs text-stone-500">
                {topic.file_name} · slides {topic.page_from}–{topic.page_to}
              </p>
            </div>
          )}

          {mode === "split" && (
            <form
              onSubmit={saveSplit}
              className="grid gap-2 sm:grid-cols-[8rem_1fr_auto] sm:items-end"
            >
              <label>
                <Label>New topic from slide</Label>
                <Input
                  type="number"
                  min={topic.page_from + 1}
                  max={topic.page_to}
                  value={splitAt}
                  onChange={(e) => setSplitAt(e.target.value)}
                  required
                />
              </label>
              <label>
                <Label>Its name</Label>
                <Input
                  value={newName}
                  maxLength={120}
                  onChange={(e) => setNewName(e.target.value)}
                  dir="auto"
                  required
                />
              </label>
              <div className="flex gap-2">
                <button
                  type="submit"
                  disabled={busy || !newName.trim()}
                  className={smallButton}
                >
                  Split
                </button>
                <button
                  type="button"
                  onClick={() => setMode("view")}
                  className={smallButton}
                >
                  Cancel
                </button>
              </div>
            </form>
          )}

          {mode === "view" && (
            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                disabled={busy}
                onClick={() => setMode("rename")}
                className={smallButton}
              >
                Rename
              </button>
              {canSplit && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => setMode("split")}
                  className={smallButton}
                >
                  Split
                </button>
              )}
              {next && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() =>
                    edits.merge.mutate({
                      topicId: topic.id,
                      withTopicId: next.id,
                    })
                  }
                  className={smallButton}
                  title={`Join with “${next.name}” (slides ${next.page_from}–${next.page_to})`}
                >
                  Merge with next
                </button>
              )}
              {!alone && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={remove}
                  className="rounded-[10px] px-2.5 py-1 text-[13px] font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-40"
                >
                  Delete
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </li>
  );
}

/** The topic that comes right after this one in the same file (by slide). */
function nextInFile(topics: Topic[], topic: Topic): Topic | undefined {
  return topics
    .filter(
      (t) => t.material_id === topic.material_id && t.page_from > topic.page_to,
    )
    .sort((a, b) => a.page_from - b.page_from)[0];
}
