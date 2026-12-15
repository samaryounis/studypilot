"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useMaterials } from "@/hooks/useMaterials";
import { useCreateQuiz } from "@/hooks/useQuiz";
import { Button } from "@/components/ui/Button";
import { Card, CardTitle } from "@/components/ui/Card";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { Input, Label, Select } from "@/components/ui/Field";

const toPage = (value: string) => (value ? Number(value) : null);

export function QuizSetup({
  courseId,
  initialMaterialId,
}: {
  courseId: string;
  initialMaterialId?: string;
}) {
  const router = useRouter();
  const materials = useMaterials(courseId);
  const create = useCreateQuiz();
  const [picked, setPicked] = useState(initialMaterialId ?? "");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [count, setCount] = useState(3);

  if (materials.isPending) return <Loading />;
  const ready = materials.data?.filter((m) => m.status === "ready") ?? [];
  if (ready.length === 0) {
    return (
      <p className="text-sm text-stone-500">
        Upload a file in Materials first. You can quiz yourself once it shows “Ready”.
      </p>
    );
  }

  const materialId = ready.some((m) => m.id === picked) ? picked : ready[0].id;
  const pageCount = ready.find((m) => m.id === materialId)?.page_count ?? undefined;

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    create.mutate(
      { material_id: materialId, page_from: toPage(from), page_to: toPage(to), count },
      { onSuccess: (quiz) => router.push(`/quizzes/${quiz.id}`) },
    );
  }

  return (
    <Card className="max-w-lg">
      <CardTitle>New quiz</CardTitle>
      <p className="mt-1 text-sm text-stone-500">
        Questions come only from the slides you pick. Ones you got wrong before come back first.
      </p>
      <form onSubmit={onSubmit} className="mt-4 space-y-3">
        <label className="block">
          <Label>File</Label>
          <Select value={materialId} onChange={(e) => setPicked(e.target.value)}>
            {ready.map((m) => (
              <option key={m.id} value={m.id}>
                {m.file_name}
              </option>
            ))}
          </Select>
        </label>
        <div className="grid grid-cols-3 gap-3">
          <label className="block">
            <Label>From slide</Label>
            <Input
              type="number"
              min={1}
              max={pageCount}
              value={from}
              onChange={(e) => setFrom(e.target.value)}
              placeholder="1"
            />
          </label>
          <label className="block">
            <Label>To slide</Label>
            <Input
              type="number"
              min={1}
              max={pageCount}
              value={to}
              onChange={(e) => setTo(e.target.value)}
              placeholder={pageCount ? String(pageCount) : "last"}
            />
          </label>
          <label className="block">
            <Label>Questions</Label>
            <Input
              type="number"
              min={1}
              max={10}
              value={count}
              onChange={(e) => setCount(Number(e.target.value) || 1)}
            />
          </label>
        </div>
        <ErrorNote error={create.error} />
        <Button type="submit" disabled={create.isPending}>
          {create.isPending ? "Writing your questions…" : "Start quiz"}
        </Button>
      </form>
    </Card>
  );
}
