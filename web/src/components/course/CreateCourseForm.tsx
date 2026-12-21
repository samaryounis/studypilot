"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useCreateCourse } from "@/hooks/useCourses";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorNote } from "@/components/ui/Feedback";
import { Input } from "@/components/ui/Field";

export function CreateCourseForm({ first }: { first: boolean }) {
  const router = useRouter();
  const create = useCreateCourse();
  const [name, setName] = useState("");

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    create.mutate(
      { name: name.trim() },
      { onSuccess: (course) => router.push(`/courses/${course.id}`) },
    );
  }

  return (
    <Card>
      <h1 className="text-[24px] font-extrabold tracking-[-0.02em]">
        {first ? "Create your first course" : "Add a course"}
      </h1>
      <p className="mt-1 text-sm text-stone-500">
        Upload your slides, ask questions about them, and quiz yourself.
      </p>
      <form onSubmit={onSubmit} className="mt-4 flex flex-col gap-3 sm:flex-row">
        <Input
          aria-label="Course name"
          dir="auto"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Course name, e.g. Algorithms"
          maxLength={120}
          required
          className="sm:flex-1"
        />
        <Button type="submit" disabled={!name.trim() || create.isPending} className="shrink-0">
          {create.isPending ? "Creating…" : "Create course"}
        </Button>
      </form>
      <div className="mt-3 empty:hidden">
        <ErrorNote error={create.error} />
      </div>
    </Card>
  );
}
