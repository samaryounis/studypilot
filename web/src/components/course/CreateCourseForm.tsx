"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useCreateCourse } from "@/hooks/useCourses";
import { Button } from "@/components/ui/Button";
import { Card, CardTitle } from "@/components/ui/Card";
import { ErrorNote } from "@/components/ui/Feedback";
import { Input, Label } from "@/components/ui/Field";

export function CreateCourseForm({ first }: { first: boolean }) {
  const router = useRouter();
  const create = useCreateCourse();
  const [name, setName] = useState("");
  const [code, setCode] = useState("");

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    create.mutate(
      { name: name.trim(), code: code.trim() || null },
      { onSuccess: (course) => router.push(`/courses/${course.id}`) },
    );
  }

  return (
    <Card className="max-w-lg">
      <CardTitle>{first ? "Create your first course" : "Add a course"}</CardTitle>
      <form onSubmit={onSubmit} className="mt-4 space-y-3">
        <label className="block">
          <Label>Course name</Label>
          <Input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Design and Analysis of Algorithms"
            maxLength={120}
            required
          />
        </label>
        <label className="block">
          <Label>Code (optional)</Label>
          <Input
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder="CS 311"
            maxLength={40}
          />
        </label>
        <ErrorNote error={create.error} />
        <Button type="submit" disabled={!name.trim() || create.isPending}>
          {create.isPending ? "Creating…" : "Create course"}
        </Button>
      </form>
    </Card>
  );
}
