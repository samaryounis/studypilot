import type { MasteryRow } from "@/lib/api/types";
import { percent } from "@/lib/stats";
import { ChartCard, StatsTable } from "./ChartCard";
import { MeterList } from "./MeterList";

const answers = (n: number) => (n === 1 ? "1 question" : `${n} questions`);

/** Mastery now: each topic of the course, or each course. */
export function MasteryCard({
  rows,
  byTopic,
}: {
  rows: MasteryRow[];
  byTopic: boolean;
}) {
  return (
    <ChartCard
      title={byTopic ? "Mastery by topic" : "Mastery by course"}
      note={
        byTopic
          ? "Your latest answer on each question, in roadmap order."
          : "Your latest answer on each question. Pick a course to see its topics."
      }
      table={
        <StatsTable
          head={[byTopic ? "Topic" : "Course", "Mastery", "Questions"]}
          rows={rows.map((r) => [
            r.name,
            r.mastery === null ? "Not quizzed yet" : percent(r.mastery),
            r.answered,
          ])}
          empty={
            byTopic
              ? "This course has no topics yet."
              : "You have no courses yet."
          }
        />
      }
    >
      {rows.length === 0 ? (
        <p className="py-6 text-sm text-stone-500">
          {byTopic
            ? "This course has no topics yet."
            : "You have no courses yet."}
        </p>
      ) : (
        <MeterList
          missing="Not quizzed yet"
          rows={rows.map((r) => ({
            key: r.topic_id ?? r.course_id,
            name: r.name,
            value: r.mastery,
            detail: answers(r.answered),
          }))}
        />
      )}
    </ChartCard>
  );
}
